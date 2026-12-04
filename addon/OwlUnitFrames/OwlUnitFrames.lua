-- Keep development in this TOC-listed file so changes work with /reload.
OwlUnitFrames = {
    version = "0.1.0",
    style = OwlStyle,
}

local style = OwlUnitFrames.style
local panelOffset = 300
local threatFontSize = 18
local threatHalo = style.effects.threatHalo
local gaugeSize = 28
local mainRaidMarkSize = 28
local gaugeTextOffset = gaugeSize + 4
-- The semicircle occupies the upper half of its transparent square cell.
local gaugeIconY = -5.25
local targetResourceHeight = 10
local settings
local enteredWorld
local player, target, targetOfTarget, pet
local preview
local layoutHeight
local nameMetricsDirty = true
local threatElapsed = 0
local targetOfTargetElapsed = 0
local unitStatusElapsed = 0
local readyCheckActive, readyCheckExpires, readyCheckRecovery
local playerReady, targetReady, readyTargetGUID
local cursorMenuContext, cursorMenuHooked
local cursorMenuNames = {player = "PlayerFrameDropDown", target = "TargetFrameDropDown", pet = "PetFrameDropDown"}
local cursorMenuGap, cursorMenuScreenInset = 8, 4

local function makeLabel(owner, fontSize)
    local label = owner:CreateFontString(nil, "OVERLAY")
    label:SetFont(style.media.healthFont, fontSize or 14, "OUTLINE")
    label:SetTextColor(1, 1, 1)
    return label
end

local iconSlots = {
    leader = {"TOPLEFT", 6, 39}, assistant = {"TOPLEFT", 6, 39}, loot = {"TOPLEFT", 26, 39},
    maintank = {"TOPLEFT", 46, 39}, mainassist = {"TOPLEFT", 66, 39},
    tank = {"TOPLEFT", -7, -21}, healer = {"TOPLEFT", -7, -21}, damage = {"TOPLEFT", -7, -21},
    combat = {"BOTTOM", -9, 9}, rest = {"BOTTOM", -9, 9},
    afk = {"BOTTOM", -9, 9}, dnd = {"BOTTOM", -9, 9},
}
local statusIconOrder = {"combat", "rest", "afk", "dnd"}

local function makeAtlasIcon(owner, button, key, relativePoint, x, y)
    local icon = CreateFrame("Frame", nil, owner)
    icon:SetWidth(18)
    icon:SetHeight(18)
    icon:SetPoint("TOPLEFT", button, relativePoint, x, y)
    local texture = style.iconTextures[key] or style.media.unitFrameIcons
    local texCoords = style.iconTexCoords[key]

    local shadow = icon:CreateTexture(nil, "BACKGROUND")
    shadow:SetTexture(texture)
    shadow:SetTexCoord(unpack(texCoords))
    shadow:SetVertexColor(unpack(style.colors.track))
    shadow:SetPoint("TOPLEFT", icon, "TOPLEFT", 0, -1)
    shadow:SetWidth(18)
    shadow:SetHeight(18)

    local foreground = icon:CreateTexture(nil, "ARTWORK")
    foreground:SetTexture(texture)
    foreground:SetTexCoord(unpack(texCoords))
    foreground:SetVertexColor(unpack(style.colors.selection))
    foreground:SetAllPoints(icon)
    icon:Hide()
    return icon
end

local function makePlayerIcons(button)
    local icons = {}
    for key, slot in pairs(iconSlots) do
        icons[key] = makeAtlasIcon(button.health, button, key, unpack(slot))
    end
    return icons
end

local function makeIndicatorLayer(button, topFrame)
    local layer = CreateFrame("Frame", nil, button)
    layer:SetAllPoints(button)
    layer:SetFrameLevel(topFrame:GetFrameLevel() + 1)
    return layer
end

local function makeIndicator(owner, button, size, x, y)
    local texture = owner:CreateTexture(nil, "OVERLAY")
    texture:SetWidth(size)
    texture:SetHeight(size)
    texture:SetPoint("TOPLEFT", button, "TOPLEFT", x, y)
    texture:Hide()
    return texture
end

local function makeRaidMark(owner, button, size, x, y)
    local mark = makeIndicator(owner, button, size, x, y)
    mark:SetTexture(style.media.raidTargetIcons)
    return mark
end

local function makeMainRaidMark(owner, button, x)
    local mark = makeRaidMark(owner, button, mainRaidMarkSize, 0, 0)
    mark:ClearAllPoints()
    mark:SetPoint("CENTER", button, "BOTTOM", x, 0)
    return mark
end

local function makePlayerIndicators(button)
    local layer = makeIndicatorLayer(button, button.resource.fill)
    button.raidMark = makeMainRaidMark(layer, button, -61)
    button.readyCheck = makeIndicator(layer, button, 32, 124, 21)

    local slot = CreateFrame("Frame", nil, layer)
    slot:SetWidth(22)
    slot:SetHeight(22)
    slot:SetPoint("TOPLEFT", button, "TOPLEFT", -10, 5)
    button.pvp = slot:CreateTexture(nil, "OVERLAY")
    button.pvp:SetPoint("CENTER", slot, "CENTER", 0, 0)
    button.pvp:Hide()
end

local makeBarArtwork = style.CreateBarArtwork
local layoutBarArtwork = style.LayoutBarArtwork
local barShape = style.barShape

local function tintBarArtwork(textures, color)
    style.TintBarArtwork(textures, unpack(color))
end

local function makeCombatFeedback(button)
    local feedback = CreateFrame("Frame", nil, button)
    feedback:SetFrameLevel(button:GetFrameLevel())
    feedback:SetAllPoints(button)
    feedback.glow = makeBarArtwork(feedback, "BACKGROUND", "glow")
    local width, height = button:GetWidth(), button:GetHeight()
    local outerRadius, innerRadius = style.GetBarRadii(height)
    layoutBarArtwork(feedback.glow, feedback, -12, 12, width + 24, height + 24, 12 + outerRadius)
    local innerGlow = makeBarArtwork(feedback, "BACKGROUND", "glow")
    layoutBarArtwork(innerGlow, feedback, -8, 8, width + 16, height + 16, 8 + outerRadius)
    for _, patch in ipairs(innerGlow) do feedback.glow[#feedback.glow + 1] = patch end
    for _, patch in ipairs(feedback.glow) do patch:SetBlendMode("ADD") end
    -- Cover the silhouette's center so missing HP stays dark during combat.
    feedback.edges = makeBarArtwork(feedback, "BORDER")
    layoutBarArtwork(feedback.edges, feedback, 0, 0, width, height, outerRadius)
    feedback.inset = makeBarArtwork(feedback, "ARTWORK")
    tintBarArtwork(feedback.inset, style.colors.track)
    local inset = barShape.border
    layoutBarArtwork(feedback.inset, feedback, inset, -inset, width - 2 * inset,
        height - 2 * inset, innerRadius)
    feedback:Hide()
    button.combatFeedback = feedback
end

local function renderCombatFeedback(button, inCombat, threatStatus)
    local feedback = button.combatFeedback
    local state
    if inCombat then
        if threatStatus == 2 or threatStatus == 3 then state = "aggro"
        elseif threatStatus == 1 then state = "warning"
        else state = "combat" end
    end
    if feedback.state == state then return end
    feedback.state = state
    if not state then feedback:Hide(); return end
    local color = style.colors.frameCombat[state]
    local glowAlpha = state == "aggro" and 1 or state == "warning" and 0.8 or 0.55
    local edgeAlpha = state == "aggro" and 1 or state == "warning" and 0.85 or 0.65
    for _, patch in ipairs(feedback.glow) do
        patch:SetVertexColor(color[1], color[2], color[3], glowAlpha)
    end
    for _, edge in ipairs(feedback.edges) do
        edge:SetVertexColor(color[1], color[2], color[3], edgeAlpha)
    end
    feedback:Show()
end

local function makeTargetResourceBar(button)
    local bar = CreateFrame("Frame", nil, button)
    bar:SetFrameLevel(button.health:GetFrameLevel() + 1)
    bar:SetHeight(targetResourceHeight)
    bar:SetPoint("TOP", button, "BOTTOM", 0, targetResourceHeight / 2)
    bar.track = makeBarArtwork(bar, "BORDER")
    bar.fill = makeBarArtwork(bar, "ARTWORK")
    tintBarArtwork(bar.track, style.colors.track)
    bar.amount = makeLabel(bar, 20)
    bar.amount:SetPoint("BOTTOM", bar, "BOTTOM", 0, 0)
    bar:Hide()
    return bar
end

local function makeGaugeTexture(gauge, layer, y, x)
    local texture = gauge:CreateTexture(nil, layer)
    texture:SetTexture(style.media.unitFrameIcons)
    texture:SetWidth(gaugeSize)
    texture:SetHeight(gaugeSize)
    texture:SetPoint("LEFT", gauge, "LEFT", x or 0, gaugeIconY + y)
    return texture
end

local function layoutThreatGauge(gauge)
    gauge:SetWidth(gaugeTextOffset + gauge.reserve:GetStringWidth())
end

local function makeThreatGauge(button)
    local gauge = CreateFrame("Frame", nil, button)
    gauge:SetHeight(gaugeSize)
    gauge:SetPoint("TOP", button, "BOTTOM", 0, -16)
    local faceCoords = style.iconTexCoords.threatGauge
    local innerTextScale = threatFontSize * threatHalo.textInnerRadiusRatio
    local outerTextScale = threatFontSize * threatHalo.textOuterRadiusRatio
    gauge.glows = {}
    -- Reuse the atlas and font; offset translucent samples form a small soft halo.
    local diagonal = 1 / math.sqrt(2)
    for _, offset in ipairs({{-1, 0}, {1, 0}, {0, -1}, {0, 1},
        {-diagonal, -diagonal}, {-diagonal, diagonal}, {diagonal, -diagonal}, {diagonal, diagonal}}) do
        local glow = {}
        glow.face = makeGaugeTexture(gauge, "BACKGROUND", offset[2] * threatHalo.iconRadius, offset[1] * threatHalo.iconRadius)
        glow.face:SetTexCoord(unpack(faceCoords))
        glow.needle = makeGaugeTexture(gauge, "BACKGROUND", offset[2] * threatHalo.iconRadius, offset[1] * threatHalo.iconRadius)
        glow.face:SetBlendMode("ADD")
        glow.needle:SetBlendMode("ADD")
        glow.text = gauge:CreateFontString(nil, "BACKGROUND")
        glow.text:SetFont(style.media.healthFont, threatFontSize)
        glow.text:SetPoint("LEFT", gauge, "LEFT", gaugeTextOffset + offset[1] * innerTextScale, offset[2] * innerTextScale)
        glow.textOuter = gauge:CreateFontString(nil, "BACKGROUND")
        glow.textOuter:SetFont(style.media.healthFont, threatFontSize)
        glow.textOuter:SetPoint("LEFT", gauge, "LEFT", gaugeTextOffset + offset[1] * outerTextScale, offset[2] * outerTextScale)
        gauge.glows[#gauge.glows + 1] = glow
    end
    gauge.faceShadow = makeGaugeTexture(gauge, "BORDER", -1)
    gauge.needleShadow = makeGaugeTexture(gauge, "BORDER", -1)
    gauge.faceShadow:SetVertexColor(unpack(style.colors.track))
    gauge.needleShadow:SetVertexColor(unpack(style.colors.track))
    gauge.face = makeGaugeTexture(gauge, "ARTWORK", 0)
    gauge.needle = makeGaugeTexture(gauge, "ARTWORK", 0)
    gauge.face:SetTexCoord(unpack(faceCoords))
    gauge.faceShadow:SetTexCoord(unpack(faceCoords))
    gauge.text = makeLabel(gauge, threatFontSize)
    gauge.text:SetPoint("LEFT", gauge, "LEFT", gaugeTextOffset, 0)
    gauge.reserve = makeLabel(gauge, threatFontSize)
    gauge.reserve:SetText("100%")
    gauge.reserve:Hide()
    layoutThreatGauge(gauge)
    gauge:Hide()
    return gauge
end

local function makeIdentity(button, isTarget, labelOwner)
    local side = isTarget and "RIGHT" or "LEFT"
    local inset = isTarget and -6 or 6
    button.name = makeLabel(labelOwner)
    button.level = makeLabel(labelOwner, 16)
    button.level:SetPoint(side, button, "BOTTOM" .. side, isTarget and -12 or 12, 0)

    if isTarget then
        button.ellipsis = makeLabel(labelOwner)
        button.ellipsis:SetPoint("BOTTOMRIGHT", button, "TOPRIGHT", inset, 3)
        button.ellipsis:SetText("...")
        button.ellipsis:Hide()
        button.nameMeasure = makeLabel(labelOwner)
        button.nameMeasure:Hide()
    else
        button.name:SetPoint("BOTTOMLEFT", button, "TOPLEFT", inset, 3)
        button.icons = makePlayerIcons(button)
    end
end

local function renderStatusBar(fill, fraction, color)
    fill:SetValue(fraction)
    if color then
        fill:SetStatusBarColor(unpack(color))
        tintBarArtwork(fill.artwork, color)
    end
    -- Native value/color updates must never expose the rectangular progress underneath.
    fill:GetStatusBarTexture():SetAlpha(0)
    local owner = fill:GetParent()
    local inset = barShape.border
    local _, innerRadius = style.GetBarRadii(owner:GetHeight())
    layoutBarArtwork(fill.artwork, fill, 0, 0, owner:GetWidth() - 2 * inset,
        owner:GetHeight() - 2 * inset, innerRadius, fraction)
end

local function makeStatusBar(owner)
    local track = makeBarArtwork(owner, "BACKGROUND")
    tintBarArtwork(track, style.colors.track)
    layoutBarArtwork(track, owner, 0, 0, owner:GetWidth(), owner:GetHeight(), style.GetBarRadii(owner:GetHeight()))

    local fill = CreateFrame("StatusBar", nil, owner)
    fill:SetPoint("TOPLEFT", owner, "TOPLEFT", 1, -1)
    fill:SetPoint("BOTTOMRIGHT", owner, "BOTTOMRIGHT", -1, 1)
    fill:SetStatusBarTexture(style.media.white)
    -- Keep native StatusBar values and colors, painting progress below its labels.
    fill:GetStatusBarTexture():SetAlpha(0)
    fill:SetMinMaxValues(0, 1)
    fill.artwork = makeBarArtwork(fill, "ARTWORK")
    renderStatusBar(fill, 0, style.colors.track)
    return fill
end

local function positionCursorUnitMenu(level, _, dropdown)
    local context, list = cursorMenuContext, DropDownList1
    if not context or (level and level ~= 1) or dropdown ~= context.menu
        or UIDROPDOWNMENU_OPEN_MENU ~= dropdown or not list or not list:IsShown() then return end
    cursorMenuContext = nil
    -- Keep initialization, actions and secure native clicks intact; move only the visible popup.
    local scale, parentScale = list:GetEffectiveScale(), UIParent:GetEffectiveScale()
    if scale <= 0 or parentScale <= 0 then return end
    local screenWidth = UIParent:GetWidth() * parentScale / scale
    local screenHeight = UIParent:GetHeight() * parentScale / scale
    local width, height = list:GetWidth(), list:GetHeight()
    local x, y = context.x / scale + cursorMenuGap, context.y / scale - cursorMenuGap
    if x + width > screenWidth - cursorMenuScreenInset then
        x = context.x / scale - cursorMenuGap - width
    end
    if y - height < cursorMenuScreenInset then
        y = context.y / scale + cursorMenuGap + height
    end
    x = math.max(cursorMenuScreenInset, math.min(x, screenWidth - width - cursorMenuScreenInset))
    y = math.min(screenHeight - cursorMenuScreenInset, math.max(y, height + cursorMenuScreenInset))
    list:ClearAllPoints()
    list:SetPoint("TOPLEFT", nil, "BOTTOMLEFT", x, y)
end

local function makeUnitButton(unit, parent, nativeButton)
    local button = CreateFrame("Button", nil, parent, "SecureUnitButtonTemplate")
    button.unit = unit
    SecureUnitButton_OnLoad(button, unit)
    if nativeButton then
        -- Let the stock secure button open its menu, including protected focus actions.
        button:SetAttribute("*type2", "click")
        button:SetAttribute("*clickbutton2", nativeButton)
        button:RegisterForClicks("LeftButtonUp", "RightButtonUp")
        if not cursorMenuHooked then
            hooksecurefunc("ToggleDropDownMenu", positionCursorUnitMenu)
            cursorMenuHooked = true
        end
        button:HookScript("PreClick", function(_, mouseButton)
            cursorMenuContext = nil
            local menuName = cursorMenuNames[unit]
            local menu = menuName and _G[menuName]
            if mouseButton == "RightButton" and enteredWorld and not preview and menu then
                local x, y = GetCursorPosition()
                cursorMenuContext = {menu = menu, x = x, y = y}
            end
        end)
        button:HookScript("PostClick", function() cursorMenuContext = nil end)
    else
        button:RegisterForClicks("LeftButtonUp")
    end
    button:SetScript("OnEnter", UnitFrame_OnEnter)
    button:SetScript("OnLeave", UnitFrame_OnLeave)
    button:SetScript("OnHide", function(self)
        if GameTooltip:IsOwned(self) then
            GameTooltip:Hide()
        end
    end)
    return button
end

local function makePanel(unit, nativeButton)
    local button = makeUnitButton(unit, UIParent, nativeButton)
    button:SetWidth(280)
    button:SetHeight(30)

    local health = makeStatusBar(button)
    button.health = health
    local isTarget = unit == "target"
    if not isTarget then makeCombatFeedback(button) end
    local labelOwner = health
    if isTarget then
        button.resource = makeTargetResourceBar(button)
        button.threat = makeThreatGauge(button)
        labelOwner = CreateFrame("Frame", nil, button)
        labelOwner:SetAllPoints(button)
        labelOwner:SetFrameLevel(button.resource:GetFrameLevel() + 1)
        local layer = makeIndicatorLayer(button, labelOwner)
        button.raidMark = makeMainRaidMark(layer, button, 61)
        button.readyCheck = makeIndicator(layer, button, 32, 68, 16)
    end
    button.center = makeLabel(labelOwner)
    button.center:SetPoint("CENTER", button, "CENTER", 0, 0)
    local side = isTarget and "LEFT" or "RIGHT"
    local inset = isTarget and 6 or -6
    button.amount = makeLabel(labelOwner)
    button.amount:SetPoint(side, button, "BOTTOM" .. side, inset, 0)
    button.percent = makeLabel(labelOwner, 20)
    button.percent:SetPoint(side, button, "TOP" .. side, inset, 0)
    makeIdentity(button, isTarget, labelOwner)

    return button
end

local function makeCompactPanel(unit, parent, nativeButton, mirrored)
    local button = makeUnitButton(unit, parent, nativeButton)
    button:SetWidth(140)
    button:SetHeight(18)
    local side, parentSide = "LEFT", "RIGHT"
    local offset, inset = 16, 4
    if mirrored then
        side, parentSide = "RIGHT", "LEFT"
        offset, inset = -16, -4
    end
    button:SetPoint("TOP" .. side, parent, "TOP" .. parentSide, offset, 0)
    button.health = makeStatusBar(button)
    button.name = makeLabel(button.health)
    button.name:SetPoint("BOTTOM" .. side, button, "TOP" .. side, inset, 3)
    button.nameMeasure = makeLabel(button.health)
    button.nameMeasure:Hide()
    button.nameLimit = button:GetWidth() - 8

    return button
end

local function makePetPanel()
    local button = makeCompactPanel("pet", player, PetFrame, true)
    makeCombatFeedback(button)
    button.amount = makeLabel(button.health, 12)
    button.amount:SetPoint("LEFT", button, "TOPLEFT", 4, 0)

    local bar = CreateFrame("Frame", nil, button)
    bar:SetWidth(button:GetWidth() * 0.7)
    bar:SetHeight(8)
    bar:SetPoint("TOPLEFT", button, "BOTTOMLEFT", 0, 0)
    bar.fill = makeStatusBar(bar)
    bar.amount = makeLabel(bar.fill, 12)
    bar.amount:SetPoint("BOTTOMLEFT", bar, "BOTTOMLEFT", 4, 0)
    bar:Hide()
    button.resource = bar
    local layer = makeIndicatorLayer(button, bar.fill)
    button.level = makeLabel(layer, 12)
    button.level:SetPoint("RIGHT", button, "BOTTOMRIGHT", -4, 0)
    button.raidMark = makeRaidMark(layer, button, 22, 56, 10)
    local _, _, _, markX = button.raidMark:GetPoint()
    -- Reserve the marker and a four-unit gap when it overlaps the name row.
    button.fullNameLimit = button.nameLimit
    button.markedNameLimit = button.nameLimit - markX - button.raidMark:GetWidth()
    button.happiness = makeIndicator(layer, button, 18, 5, -34)
    button.happiness:SetTexture(style.media.petHappiness)
    button.combatIcon = makeAtlasIcon(layer, button, "combat", "TOPLEFT", 35, -34)
    button.attackIcon = makeAtlasIcon(layer, button, "mainassist", "TOPLEFT", 65, -34)
    return button
end

local function makePlayerResourceBar()
    -- Inherit the player panel's secure vehicle visibility and vertical position.
    local bar = CreateFrame("Frame", nil, player)
    bar:SetWidth(280)
    bar:SetHeight(8)
    bar:SetPoint("TOP", player, "TOP", panelOffset, 0)
    bar.fill = makeStatusBar(bar)
    bar.amount = makeLabel(bar.fill, 20)
    bar.amount:SetPoint("BOTTOM", bar, "BOTTOM", 0, 0)
    bar:Hide()
    return bar
end

local function configureNativePanels()
    local hiddenParent = CreateFrame("Frame", nil, UIParent)
    hiddenParent:SetAllPoints(UIParent)
    hiddenParent:Hide()

    -- Blizzard swaps PlayerFrame and PetFrame units for vehicles, even in combat.
    -- Its own Show/Hide calls must still work inside the vehicle-only parent.
    local vehicleParent = CreateFrame("Frame", nil, UIParent)
    vehicleParent:SetAllPoints(UIParent)
    RegisterStateDriver(vehicleParent, "visibility", "[vehicleui] show; hide")
    if PetFrame then
        local previousParent = PetFrame:GetParent()
        local anchors = {}
        for i = 1, PetFrame:GetNumPoints() do
            local point, frame, relativePoint, x, y = PetFrame:GetPoint(i)
            anchors[i] = {point, frame or previousParent or UIParent, relativePoint, x, y}
        end
        PetFrame:SetParent(vehicleParent)
        PetFrame:ClearAllPoints()
        for _, anchor in ipairs(anchors) do
            PetFrame:SetPoint(unpack(anchor))
        end
    end

    PlayerFrame:SetParent(vehicleParent)
    RegisterStateDriver(player, "visibility", "[vehicleui] hide; show")
    if TargetFrame then TargetFrame:SetParent(hiddenParent) end
end

local function layoutPanels()
    local height = UIParent:GetHeight()
    if InCombatLockdown() or height == layoutHeight then
        return
    end
    layoutHeight = height
    local y = height * 0.25
    player:ClearAllPoints()
    player:SetPoint("CENTER", UIParent, "BOTTOM", -panelOffset, y)
    target:ClearAllPoints()
    target:SetPoint("CENTER", UIParent, "BOTTOM", panelOffset, y)
end

local function isAmount(value)
    return type(value) == "number" and value >= 0 and value < math.huge
end

local function renderHealthFill(health, current, maximum, color)
    local fraction = isAmount(current) and isAmount(maximum) and maximum > 0 and math.min(current / maximum, 1)
    renderStatusBar(health, fraction or 0, color or style.colors.track)
    return fraction
end

local function renderHealth(button, current, maximum, color, status)
    local fraction = renderHealthFill(button.health, current, maximum, color)
    local amountText, percentText = "", ""
    if color then
        amountText = style.FormatNumber(current)
        percentText = fraction and math.floor(fraction * 100 + 0.5) .. "%" or "—"
    end
    button.center:SetText(status or "")
    button.amount:SetText(amountText)
    button.percent:SetText(percentText)
end

local function healthColor(unit)
    if UnitIsPlayer(unit) then
        local _, class = UnitClass(unit)
        local color = style.colors.class[class]
        if color then return color end
    end
    local reaction = UnitReaction(unit, "player")
    if reaction and reaction < 4 then return style.colors.reaction.hostile end
    if reaction and reaction > 4 then return style.colors.reaction.friendly end
    return style.colors.reaction.neutral
end

local function unitStatus(unit)
    if not UnitIsConnected(unit) then
        return "Не в сети"
    elseif UnitIsGhost(unit) then
        return "Призрак"
    elseif UnitIsDead(unit) then
        return "Мёртв"
    end
end

local function updateCombatFeedback(button)
    local unit = button.unit
    if not UnitExists(unit) or unitStatus(unit) then
        renderCombatFeedback(button)
    else
        renderCombatFeedback(button, UnitAffectingCombat(unit), UnitThreatSituation(unit))
    end
end

local function updatePanel(button)
    local unit = button.unit
    if not UnitExists(unit) then
        renderHealth(button)
        return
    end
    local status = unitStatus(unit)
    if status then
        renderHealth(button, nil, nil, nil, status)
    else
        renderHealth(button, UnitHealth(unit), UnitHealthMax(unit), healthColor(unit))
    end
end

local function layoutTargetResource()
    local bar = target.resource
    if not bar.fraction then return end

    local width = target:GetWidth()
    local _, _, _, amountInset = target.amount:GetPoint()
    local _, _, _, levelOffset = target.level:GetPoint()
    local occupied = math.max(amountInset + target.amount:GetStringWidth(),
        target.level:GetStringWidth() - levelOffset)
    local barWidth = math.min(width * 0.6, width - 2 * (occupied + 6))
    -- The fill needs room between the one-unit borders.
    if barWidth <= 2 then
        bar:Hide()
        return
    end
    bar:SetWidth(barWidth)
    local outerRadius, innerRadius = style.GetBarRadii(targetResourceHeight)
    layoutBarArtwork(bar.track, bar, 0, 0, barWidth, targetResourceHeight, outerRadius)
    layoutBarArtwork(bar.fill, bar, 1, -1, barWidth - 2, targetResourceHeight - 2, innerRadius, bar.fraction)
    if bar.amount:GetStringWidth() <= barWidth then bar.amount:Show() else bar.amount:Hide() end
    bar:Show()
end

local function renderResource(button, current, maximum, token)
    local bar = button.resource
    if not isAmount(maximum) or maximum == 0 then
        bar:Hide()
        bar.amount:SetText("")
        if button == target then
            bar.fraction = nil
            local _, innerRadius = style.GetBarRadii(targetResourceHeight)
            layoutBarArtwork(bar.fill, bar, 1, -1, math.max(0, (bar:GetWidth() or 0) - 2), targetResourceHeight - 2, innerRadius, 0)
        else
            renderStatusBar(bar.fill, 0)
        end
        return
    end
    local colors = style.colors.resource
    local color = colors[token] or colors.MANA
    local fraction = isAmount(current) and math.min(current / maximum, 1)
    bar.amount:SetText(style.FormatNumber(current))
    fraction = fraction or 0
    if button == target then
        if bar.color ~= color then
            tintBarArtwork(bar.fill, color)
            bar.color = color
        end
        bar.fraction = fraction
        layoutTargetResource()
    else
        renderStatusBar(bar.fill, fraction, color)
        bar:Show()
    end
end

local function updateResource(button)
    local unit = button.unit
    if not UnitExists(unit) or unitStatus(unit) then
        renderResource(button)
        return
    end
    local powerType, token = UnitPowerType(unit)
    renderResource(button, UnitPower(unit, powerType), UnitPowerMax(unit, powerType), token)
end

local function renderTargetName(button, name, isPlayer, metricsChanged)
    if not metricsChanged and name == button.lastName and isPlayer == button.lastNameWasPlayer then
        return
    end
    button.lastName, button.lastNameWasPlayer = name, isPlayer
    local ellipsis = button.ellipsis
    if ellipsis then ellipsis:Hide() end
    if not name or name == "" then
        button.name:SetText("")
        return
    end

    local size = 14
    local measure = button.nameMeasure
    measure:SetFont(style.media.healthFont, size, "OUTLINE")
    measure:SetText(name)
    local limit = button.nameLimit
    if isPlayer then
        while size > 1 and measure:GetStringWidth() > limit do
            size = size - 1
            measure:SetFont(style.media.healthFont, size, "OUTLINE")
        end
    elseif measure:GetStringWidth() > limit then
        local suffix = ellipsis and "" or "..."
        local boundary = #name + 1
        repeat
            boundary = boundary - 1
            -- Move to the first byte of the code point being removed.
            while boundary > 1 do
                local byte = name:byte(boundary)
                if byte < 128 or byte >= 192 then break end
                boundary = boundary - 1
            end
            measure:SetText(name:sub(1, boundary - 1) .. suffix)
        until boundary == 1 or measure:GetStringWidth() <= limit
        name = name:sub(1, boundary - 1) .. suffix
        if ellipsis then ellipsis:Show() end
    end
    button.name:SetFont(style.media.healthFont, size, "OUTLINE")
    button.name:SetText(name)
end

local function refreshNameMetrics()
    if not nameMetricsDirty or InCombatLockdown() then
        return
    end
    nameMetricsDirty = false
    local ellipsisWidth = target.ellipsis:GetStringWidth()
    target.nameLimit = target:GetWidth() * 0.7 - ellipsisWidth
    target.name:ClearAllPoints()
    target.name:SetPoint("BOTTOMRIGHT", target, "TOPRIGHT", -6 - ellipsisWidth, 3)
    renderTargetName(target, target.lastName, target.lastNameWasPlayer, true)
    renderTargetName(targetOfTarget, targetOfTarget.lastName, targetOfTarget.lastNameWasPlayer, true)
    renderTargetName(pet, pet.lastName, false, true)
end

local function onLayoutChanged()
    nameMetricsDirty = true
    layoutPanels()
    refreshNameMetrics()
    layoutTargetResource()
    layoutThreatGauge(target.threat)
end

local function renderLevel(label, level, color)
    if color then
        label:SetText(string.format("lv |cff%02x%02x%02x%s|r", math.floor(color[1] * 255 + 0.5),
            math.floor(color[2] * 255 + 0.5), math.floor(color[3] * 255 + 0.5), level))
    else
        label:SetText(level and "lv " .. level or "")
    end
end

local function targetLevelColor(level)
    local difficulty = style.colors.difficulty
    if level <= 0 then return difficulty.impossible end
    if UnitCanAttack("player", "target") then
        local native = GetQuestDifficultyColor(level)
        for key, color in pairs(difficulty) do
            local reference = QuestDifficultyColors[key]
            if native.r == reference.r and native.g == reference.g and native.b == reference.b then
                return color
            end
        end
    end
    return difficulty.difficult
end

local function updateIdentity(button)
    local unit = button.unit
    if not UnitExists(unit) then
        if button == target then renderTargetName(button) else button.name:SetText("") end
        renderLevel(button.level)
        return
    end
    local name = UnitName(unit)
    local level = UnitLevel(unit) or -1
    if button == target then
        renderTargetName(button, name, UnitIsPlayer(unit))
        renderLevel(button.level, level > 0 and level or "??", targetLevelColor(level))
    else
        button.name:SetText(name or "")
        renderLevel(button.level, level > 0 and level or nil)
    end
end

local function renderRaidMark(button, raidIndex)
    local mark = button.raidMark
    if raidIndex == 0 then raidIndex = nil end
    if raidIndex == mark.index then return end
    mark.index = raidIndex
    if raidIndex then
        SetRaidTargetIconTexture(mark, raidIndex)
        mark:Show()
    else
        mark:Hide()
    end
end

local function updateRaidMark(button)
    local unit = button.unit
    renderRaidMark(button, UnitExists(unit) and GetRaidTargetIndex(unit) or nil)
end

local function renderIndicatorTexture(icon, texture)
    if icon.texturePath == texture then return end
    icon.texturePath = texture
    icon:SetTexture(texture)
    if texture then icon:Show() else icon:Hide() end
end

local function renderPvp(key)
    local icon = player.pvp
    local artwork = style.pvpIcons[key]
    local texture = artwork and artwork.texture
    if icon.texturePath == texture then return end
    renderIndicatorTexture(icon, texture)
    if artwork then
        local left, right, top, bottom = unpack(artwork.bounds)
        local width, height = right - left, bottom - top
        local scale = icon:GetParent():GetWidth() / math.max(width, height)
        icon:SetWidth(width * scale)
        icon:SetHeight(height * scale)
        icon:SetTexCoord(left, right, top, bottom)
    end
end

local function updatePvp()
    local key
    if UnitExists("player") then
        if UnitIsPVPFreeForAll("player") then
            key = "FFA"
        elseif UnitIsPVP("player") then
            key = UnitFactionGroup("player")
        end
    end
    renderPvp(key)
end

local function renderReadyCheck(button, status)
    renderIndicatorTexture(button.readyCheck, style.readyCheckTextures[status])
end

local function clearReadyCheck()
    readyCheckActive, readyCheckExpires = nil, nil
    playerReady, targetReady, readyTargetGUID = nil, nil, nil
    if player and not preview then
        renderReadyCheck(player)
        renderReadyCheck(target)
    end
end

local function updateReadyCheck(allowRecovery)
    local recovering = allowRecovery and readyCheckRecovery
    if not (readyCheckActive or readyCheckExpires or recovering) then
        clearReadyCheck()
        return
    end
    if not UnitExists("player")
        or (GetNumPartyMembers() == 0 and GetNumRaidMembers() == 0) then
        -- Wait for the first roster at login, but abandon recovery on a later departure.
        if readyCheckRecovery == "group" then readyCheckRecovery = nil end
        clearReadyCheck()
        return
    end

    if readyCheckActive then
        readyCheckRecovery = nil
    elseif recovering then
        if (GetReadyCheckTimeLeft() or 0) > 0 then
            readyCheckActive, readyCheckRecovery = true, nil
        else
            readyCheckRecovery = "group"
        end
    end
    if not (readyCheckActive or readyCheckExpires) then
        clearReadyCheck()
        return
    end

    local guid, isSelf
    if UnitExists("target") and UnitIsPlayer("target") and UnitIsConnected("target") then
        isSelf = UnitIsUnit("target", "player")
        if isSelf or UnitInParty("target") or UnitInRaid("target") then
            guid = UnitGUID("target")
        end
    end

    if readyCheckActive then
        playerReady = GetReadyCheckStatus("player")
        if guid and not isSelf then
            readyTargetGUID = guid
            targetReady = GetReadyCheckStatus("target")
        elseif readyTargetGUID then
            -- Keep observing the last member even while the target is absent or unrelated.
            local prefix, count = "party", GetNumPartyMembers()
            if GetNumRaidMembers() > 0 then prefix, count = "raid", GetNumRaidMembers() end
            for index = 1, count do
                local unit = prefix .. index
                if UnitGUID(unit) == readyTargetGUID then
                    targetReady = GetReadyCheckStatus(unit) or targetReady
                    break
                end
            end
        end
    end
    if not preview then
        renderReadyCheck(player, playerReady)
        local status
        if isSelf then
            status = playerReady
        elseif guid and guid == readyTargetGUID then
            status = targetReady
        end
        renderReadyCheck(target, status)
    end
end

local function finishReadyCheck()
    readyCheckRecovery = nil
    if readyCheckActive then
        readyCheckActive, readyCheckExpires = nil, GetTime() + 10
        -- Wrath may clear the API statuses by the time the finish event fires.
        if playerReady == "waiting" then playerReady = "notready" end
        if targetReady == "waiting" then targetReady = "notready" end
    end
    updateReadyCheck()
end

local function renderTargetOfTarget(name, isPlayer, current, maximum, color, raidIndex)
    renderTargetName(targetOfTarget, name, isPlayer)
    renderHealthFill(targetOfTarget.health, current, maximum, color)
    renderRaidMark(targetOfTarget, raidIndex)
end

local function updateTargetOfTarget()
    local unit = targetOfTarget.unit
    if not UnitExists(unit) then
        renderTargetOfTarget()
        return
    end
    local current, maximum
    if not unitStatus(unit) then
        current, maximum = UnitHealth(unit), UnitHealthMax(unit)
    end
    renderTargetOfTarget(UnitName(unit), UnitIsPlayer(unit), current, maximum, healthColor(unit), GetRaidTargetIndex(unit))
end

local function renderPet(name, current, maximum, color, raidIndex, level)
    local nameLimit = raidIndex and raidIndex ~= 0 and pet.markedNameLimit or pet.fullNameLimit
    local limitChanged = pet.nameLimit ~= nameLimit
    pet.nameLimit = nameLimit
    renderTargetName(pet, name, false, limitChanged)
    renderHealthFill(pet.health, current, maximum, color)
    pet.amount:SetText(color and style.FormatNumber(current) or "")
    if isAmount(level) and level > 0 then
        renderLevel(pet.level, math.floor(level))
        pet.level:Show()
    else
        renderLevel(pet.level)
        pet.level:Hide()
    end
    renderRaidMark(pet, raidIndex)
end

local function renderPetStatuses(happiness, inCombat, attacking)
    local icon = pet.happiness
    local coords = style.petHappinessTexCoords[happiness]
    if coords then
        if icon.status ~= happiness then icon:SetTexCoord(unpack(coords)) end
        icon.status = happiness
        icon:Show()
    else
        icon.status = nil
        icon:Hide()
    end
    if inCombat then pet.combatIcon:Show() else pet.combatIcon:Hide() end
    if attacking then pet.attackIcon:Show() else pet.attackIcon:Hide() end
end

local function updatePetStatuses()
    updateCombatFeedback(pet)
    if not UnitExists("pet") or unitStatus("pet") then
        renderPetStatuses()
        return
    end
    local _, isHunterPet = HasPetUI()
    local happiness = isHunterPet and GetPetHappiness()
    renderPetStatuses(happiness, UnitAffectingCombat("pet"), IsPetAttackActive())
end

local function updatePet()
    local unit = pet.unit
    if not UnitExists(unit) then
        renderPet()
    else
        local current, maximum, color
        if not unitStatus(unit) then
            current, maximum, color = UnitHealth(unit), UnitHealthMax(unit), healthColor(unit)
        end
        renderPet(UnitName(unit), current, maximum, color, GetRaidTargetIndex(unit), UnitLevel(unit))
    end
    updateResource(pet)
    updatePetStatuses()
end

local needleU0, needleU1, needleV0, needleV1 = unpack(style.iconTexCoords.threatNeedle)
local needleU = (needleU0 + needleU1) / 2
local needleV = (needleV0 + needleV1) / 2
-- The central square can rotate through any angle without sampling the next cell.
local needleHalf = (needleU1 - needleU0) / (2 * math.sqrt(2))

local function setNeedleTexCoords(gauge, ...)
    gauge.needle:SetTexCoord(...)
    gauge.needleShadow:SetTexCoord(...)
    for _, glow in ipairs(gauge.glows) do glow.needle:SetTexCoord(...) end
end

local function rotateThreatNeedle(gauge, fraction)
    local angle = (0.5 - fraction) * math.pi
    local c, s = needleHalf * math.cos(angle), needleHalf * math.sin(angle)
    -- SetTexCoord takes the upper-left, lower-left, upper-right and lower-right corners.
    setNeedleTexCoords(gauge,
        needleU - c + s, needleV - s - c,
        needleU - c - s, needleV - s + c,
        needleU + c + s, needleV + s - c,
        needleU + c - s, needleV + s + c)
end

local function renderThreat(status, scaledPercent)
    local gauge = target.threat
    local color = style.colors.threatGauge[status]
    if not color or not isAmount(scaledPercent) then
        gauge.fraction = nil
        gauge.text:SetText("")
        for _, glow in ipairs(gauge.glows) do
            glow.text:SetText("")
            glow.textOuter:SetText("")
        end
        gauge:Hide()
        return
    end
    local percent = math.min(scaledPercent, 100)
    local fraction = percent / 100
    if gauge.fraction ~= fraction then
        rotateThreatNeedle(gauge, fraction)
        gauge.fraction = fraction
    end
    if gauge.color ~= color then
        gauge.color = color
        gauge.face:SetVertexColor(unpack(color))
        gauge.needle:SetVertexColor(unpack(color))
        gauge.text:SetTextColor(unpack(color))
    end
    local text = math.floor(percent + 0.5) .. "%"
    local alpha = fraction * threatHalo.iconAlpha
    for _, glow in ipairs(gauge.glows) do
        glow.face:SetVertexColor(color[1], color[2], color[3], alpha)
        glow.needle:SetVertexColor(color[1], color[2], color[3], alpha)
        glow.text:SetTextColor(color[1], color[2], color[3], fraction * threatHalo.textInnerAlpha)
        glow.text:SetText(text)
        glow.textOuter:SetTextColor(color[1], color[2], color[3], fraction * threatHalo.textOuterAlpha)
        glow.textOuter:SetText(text)
    end
    gauge.text:SetText(text)
    gauge:Show()
end

local function updateThreat()
    if UnitExists("target") and UnitIsConnected("target") and not UnitIsDead("target")
        and not UnitIsGhost("target") and UnitCanAttack("player", "target") then
        local _, status, scaledPercent = UnitDetailedThreatSituation("player", "target")
        renderThreat(status, scaledPercent)
    else
        renderThreat()
    end
end

local function renderPlayerIcons(state)
    for key, icon in pairs(player.icons) do
        if state[key] then icon:Show() else icon:Hide() end
    end
    local count = 0
    for _, key in ipairs(statusIconOrder) do
        if state[key] then count = count + 1 end
    end
    local x = -(count * 18 + math.max(0, count - 1) * 2) / 2
    for _, key in ipairs(statusIconOrder) do
        if state[key] then
            local icon = player.icons[key]
            icon:ClearAllPoints()
            icon:SetPoint("TOPLEFT", player, "BOTTOM", x, 9)
            x = x + 20
        end
    end
end

local function updatePlayerIcons()
    local state = {}
    if UnitExists("player") then
        state.combat = UnitAffectingCombat("player")
        state.rest = not state.combat and IsResting()
        state.afk = UnitIsAFK("player")
        state.dnd = not state.afk and UnitIsDND("player")

        local inRaid = GetNumRaidMembers() > 0
        if inRaid or GetNumPartyMembers() > 0 then
            if inRaid then
                state.leader = IsRaidLeader()
                state.assistant = not state.leader and IsRaidOfficer()
            else
                state.leader = IsPartyLeader()
            end
            local method, partyMaster, raidMaster = GetLootMethod()
            state.loot = method == "master" and (partyMaster == 0
                or (inRaid and raidMaster and raidMaster > 0 and UnitIsUnit("raid" .. raidMaster, "player")))
            state.maintank = GetPartyAssignment("MAINTANK", "player")
            state.mainassist = GetPartyAssignment("MAINASSIST", "player")
            local tank, healer, damage = UnitGroupRolesAssigned("player")
            state.tank = tank
            state.healer = not tank and healer
            state.damage = not tank and not healer and damage
        end
    end
    renderPlayerIcons(state)
end

local function updateLiveUnit(button, healthEvent)
    updatePanel(button)
    if button == player then updateCombatFeedback(button) end
    if not healthEvent then updateIdentity(button) end
    updateResource(button)
    if button == target then
        updateThreat()
    end
    if not healthEvent or not UnitExists(button.unit) then
        updateRaidMark(button)
        if button == player then
            updatePlayerIcons()
            updatePvp()
        end
    end
end

local function refreshPanels(restoreCheck)
    if restoreCheck and not readyCheckActive and not readyCheckExpires then
        readyCheckRecovery = "world"
    end
    updateReadyCheck(restoreCheck)
    if preview then
        renderHealth(player, 24350, 30000, style.colors.class.DRUID)
        renderHealth(target, 186400, 186400 / 0.73, style.colors.reaction.hostile)
        renderResource(player, 4500, 6000, "MANA")
        player.name:SetText("Сова")
        renderLevel(player.level, 80)
        renderTargetName(target, "Древний хранитель Забытых Пещер", false)
        renderLevel(target.level, 83, style.colors.difficulty.verydifficult)
        renderResource(target, 4500, 6000, "MANA")
        renderThreat(0, 67)
        renderTargetOfTarget("Дозорная", true, 7200, 12000, style.colors.class.MAGE, 8)
        renderPet("Ворон", 8400, 12000, style.colors.reaction.friendly, 4, 80)
        renderResource(pet, 72, 100, "FOCUS")
        renderPetStatuses(3, true, true)
        renderCombatFeedback(player, true, 0)
        renderCombatFeedback(pet, true, 3)
        renderRaidMark(player, 1)
        renderRaidMark(target, 7)
        renderPvp("Alliance")
        renderReadyCheck(player, "ready")
        renderReadyCheck(target)
        renderPlayerIcons({leader = true, loot = true, damage = true, combat = true})
    else
        updateLiveUnit(player)
        updateLiveUnit(target)
        updateTargetOfTarget()
        updatePet()
    end
end

local function applySettings(enteringWorld)
    if not enteredWorld or InCombatLockdown() then
        return
    end
    local firstSetup = not player
    if firstSetup then
        player = makePanel("player", PlayerFrame)
        target = makePanel("target", TargetFrame)
        local function updateTargetIndicators()
            if enteredWorld and not preview then
                updateRaidMark(target)
                updateReadyCheck()
            end
        end
        target:SetScript("OnShow", updateTargetIndicators)
        target:HookScript("OnHide", function(self)
            if not UnitExists(self.unit) then updateTargetIndicators() end
        end)
        targetOfTarget = makeCompactPanel("targettarget", target)
        local layer = makeIndicatorLayer(targetOfTarget, targetOfTarget.health)
        targetOfTarget.raidMark = makeRaidMark(layer, targetOfTarget, 22, 59, -7)
        targetOfTarget:SetScript("OnShow", function()
            if enteredWorld and not preview then updateTargetOfTarget() end
        end)
        targetOfTarget:HookScript("OnHide", function(self)
            if enteredWorld and not preview and not UnitExists(self.unit) then updateTargetOfTarget() end
        end)
        pet = makePetPanel()
        pet:SetScript("OnShow", function()
            if enteredWorld and not preview then updatePet() end
        end)
        pet:HookScript("OnHide", function(self)
            if enteredWorld and not preview and not UnitExists(self.unit) then updatePet() end
        end)
        player.resource = makePlayerResourceBar()
        makePlayerIndicators(player)
        UIParent:HookScript("OnSizeChanged", onLayoutChanged)
    end
    layoutPanels()
    refreshNameMetrics()

    if preview ~= settings.configMode then
        preview = settings.configMode
        threatElapsed = 0
        targetOfTargetElapsed = 0
        player:EnableMouse(not preview)
        target:EnableMouse(not preview)
        targetOfTarget:EnableMouse(not preview)
        pet:EnableMouse(not preview)
        if preview then
            if GameTooltip:IsOwned(player) or GameTooltip:IsOwned(target)
                or GameTooltip:IsOwned(targetOfTarget) or GameTooltip:IsOwned(pet) then
                GameTooltip:Hide()
            end
            UnregisterUnitWatch(target)
            UnregisterUnitWatch(targetOfTarget)
            UnregisterUnitWatch(pet)
            target:Show()
            targetOfTarget:Show()
            pet:Show()
        else
            -- UnitWatch controls live unit visibility even during combat.
            RegisterUnitWatch(target)
            RegisterUnitWatch(targetOfTarget)
            RegisterUnitWatch(pet)
        end
    end
    refreshPanels(firstSetup or enteringWorld)
    if firstSetup then
        configureNativePanels()
    end
end

local function showStatus()
    local mode = settings.configMode and "включён" or "выключен"
    local suffix = ""
    if InCombatLockdown() then
        if not player then
            suffix = " Панели появятся после боя."
        elseif preview ~= settings.configMode then
            mode = settings.configMode and "включится после боя" or "выключится после боя"
        end
    end
    print("OwlUnitFrames v" .. OwlUnitFrames.version .. ": режим настройки " .. mode .. "." .. suffix)
end

-- Wrath reports power changes through type-specific unit events.
local powerEvents = {
    UNIT_DISPLAYPOWER = true, UNIT_EXITED_VEHICLE = true,
    UNIT_MANA = true, UNIT_MAXMANA = true, UNIT_ENERGY = true, UNIT_MAXENERGY = true,
    UNIT_RAGE = true, UNIT_MAXRAGE = true, UNIT_FOCUS = true, UNIT_MAXFOCUS = true,
    UNIT_HAPPINESS = true, UNIT_MAXHAPPINESS = true,
    UNIT_RUNIC_POWER = true, UNIT_MAXRUNIC_POWER = true,
}
local compactUnitEvents = {
    UNIT_HEALTH = true, UNIT_MAXHEALTH = true, UNIT_NAME_UPDATE = true, UNIT_FACTION = true, UNIT_LEVEL = true,
    PLAYER_FLAGS_CHANGED = true, PLAYER_DEAD = true, PLAYER_ALIVE = true, PLAYER_UNGHOST = true,
}
local driver = CreateFrame("Frame")
for event in pairs(powerEvents) do
    driver:RegisterEvent(event)
end
for _, event in ipairs({
    "ADDON_LOADED", "PLAYER_ENTERING_WORLD", "PLAYER_LEAVING_WORLD", "PLAYER_REGEN_ENABLED", "PLAYER_TARGET_CHANGED",
    "UNIT_TARGET", "RAID_TARGET_UPDATE", "UNIT_PET", "PET_UI_UPDATE", "PET_ATTACK_START", "PET_ATTACK_STOP", "UNIT_COMBAT",
    "UNIT_HEALTH", "UNIT_MAXHEALTH", "UNIT_FACTION", "UNIT_FLAGS", "PLAYER_FLAGS_CHANGED",
    "PLAYER_DEAD", "PLAYER_ALIVE", "PLAYER_UNGHOST", "PARTY_MEMBERS_CHANGED",
    "RAID_ROSTER_UPDATE", "CVAR_UPDATE", "DISPLAY_SIZE_CHANGED", "UNIT_NAME_UPDATE", "UNIT_LEVEL", "PLAYER_LEVEL_UP",
    "UNIT_THREAT_SITUATION_UPDATE", "UNIT_THREAT_LIST_UPDATE", "PLAYER_REGEN_DISABLED",
    "PLAYER_UPDATE_RESTING", "PARTY_LEADER_CHANGED", "PARTY_LOOT_METHOD_CHANGED", "PLAYER_ROLES_ASSIGNED",
    "READY_CHECK", "READY_CHECK_CONFIRM", "READY_CHECK_FINISHED",
}) do
    driver:RegisterEvent(event)
end
driver:SetScript("OnUpdate", function(self, elapsed)
    if readyCheckExpires and GetTime() >= readyCheckExpires then clearReadyCheck() end
    -- Refresh aggregate threat even without a selected enemy or a pet combat event.
    if enteredWorld and player and not preview then
        unitStatusElapsed = unitStatusElapsed + elapsed
        if unitStatusElapsed >= 0.2 then
            unitStatusElapsed = 0
            if player:IsVisible() then updateCombatFeedback(player) end
            if pet:IsVisible() then updatePetStatuses() end
        end
    else
        unitStatusElapsed = 0
    end
    if not enteredWorld or not target or preview or not target:IsVisible() then
        threatElapsed = 0
        targetOfTargetElapsed = 0
        return
    end
    threatElapsed = threatElapsed + elapsed
    if threatElapsed >= 0.5 then
        threatElapsed = 0
        updateThreat()
    end
    -- Wrath may not send compound unit events for all target-of-target changes.
    targetOfTargetElapsed = targetOfTargetElapsed + elapsed
    if targetOfTargetElapsed >= 0.2 then
        targetOfTargetElapsed = 0
        updateTargetOfTarget()
    end
end)
driver:SetScript("OnEvent", function(self, event, unit)
    if event == "ADDON_LOADED" then
        if unit == "OwlUnitFrames" then
            if type(OwlUnitFramesDB) ~= "table" then
                OwlUnitFramesDB = {}
            end
            settings = OwlUnitFramesDB
            settings.configMode = settings.configMode == true
            settings.iconTextureSample = nil -- Remove the retired texture experiment preference.
            self:UnregisterEvent("ADDON_LOADED")
        end
    elseif not settings then
        return
    elseif event == "PLAYER_ENTERING_WORLD" then
        enteredWorld = true
        applySettings(true)
        if not player then
            showStatus()
        elseif InCombatLockdown() then
            refreshPanels(true)
        end
    elseif event == "PLAYER_LEAVING_WORLD" then
        enteredWorld = false
        readyCheckRecovery = nil
        clearReadyCheck()
        if player and not preview then
            renderPvp()
            renderRaidMark(player)
            renderRaidMark(target)
            renderRaidMark(targetOfTarget)
            renderRaidMark(pet)
            renderPetStatuses()
            renderCombatFeedback(player)
            renderCombatFeedback(pet)
        end
    elseif event == "PLAYER_REGEN_ENABLED" then
        local pending = not player or preview ~= settings.configMode
        applySettings()
        if pending and player and preview == settings.configMode then
            showStatus()
        end
    elseif player and (event == "CVAR_UPDATE" or event == "DISPLAY_SIZE_CHANGED") then
        onLayoutChanged()
    elseif player and enteredWorld then
        if event == "READY_CHECK" then
            clearReadyCheck()
            readyCheckActive, readyCheckExpires, readyCheckRecovery = true, nil, "world"
            updateReadyCheck()
            return
        elseif event == "READY_CHECK_CONFIRM" then
            updateReadyCheck(true)
            return
        elseif event == "READY_CHECK_FINISHED" then
            finishReadyCheck()
            return
        elseif event == "PARTY_MEMBERS_CHANGED" or event == "RAID_ROSTER_UPDATE" then
            updateReadyCheck(true)
        elseif event == "PLAYER_TARGET_CHANGED" then
            updateReadyCheck()
        end
        if preview then return end

        if event == "PLAYER_TARGET_CHANGED" then
            threatElapsed = 0
            targetOfTargetElapsed = 0
            updateLiveUnit(target)
            updateTargetOfTarget()
        elseif event == "UNIT_TARGET" then
            if unit and (unit == "target" or UnitIsUnit(unit, "target")) then
                updateTargetOfTarget()
            end
        elseif event == "RAID_TARGET_UPDATE" then
            updateRaidMark(player)
            updateRaidMark(target)
            updateTargetOfTarget()
            updatePet()
        elseif event == "UNIT_PET" or event == "PET_UI_UPDATE" then
            if event == "PET_UI_UPDATE" or unit == "player" then updatePet() end
        elseif event == "PET_ATTACK_START" or event == "PET_ATTACK_STOP" then
            updatePetStatuses()
        elseif event == "UNIT_COMBAT" or event == "UNIT_FLAGS" then
            if unit and (unit == "pet" or UnitIsUnit(unit, "pet")) then updatePetStatuses() end
            if unit and (unit == "player" or UnitIsUnit(unit, "player")) then updateCombatFeedback(player) end
        elseif powerEvents[event] then
            if unit == "player" then updateResource(player) end
            if unit == "target" then updateResource(target) end
            if unit and (unit == "pet" or UnitIsUnit(unit, "pet")) then
                updateResource(pet)
                if event == "UNIT_HAPPINESS" then updatePetStatuses() end
            end
        elseif event == "UNIT_THREAT_SITUATION_UPDATE" or event == "UNIT_THREAT_LIST_UPDATE" then
            updateCombatFeedback(player)
            updateCombatFeedback(pet)
            if not unit or unit == "player" or unit == "target" or UnitIsUnit(unit, "target") then
                updateThreat()
            end
        elseif event == "PLAYER_LEVEL_UP" then
            updateIdentity(player)
            updateIdentity(target)
            layoutTargetResource()
        else
            local healthEvent = event == "UNIT_HEALTH" or event == "UNIT_MAXHEALTH"
            if healthEvent and (unit == "target" or unit == "player"
                or (unit and (UnitIsUnit(unit, "target") or UnitIsUnit(unit, "player")))) then
                updateReadyCheck()
            end
            if compactUnitEvents[event] and (not unit or unit == "targettarget" or UnitIsUnit(unit, "targettarget")
                or (event == "UNIT_FACTION" and unit == "player")) then
                updateTargetOfTarget()
            end
            if compactUnitEvents[event] and (not unit or unit == "pet" or UnitIsUnit(unit, "pet")) then
                updatePet()
            end
            if not unit or unit == "player" or UnitIsUnit(unit, "player") then
                updateLiveUnit(player, healthEvent)
            end
            if not unit or unit == "target" or UnitIsUnit(unit, "target")
                or (unit == "player" and (event == "UNIT_FACTION" or event == "UNIT_LEVEL")) then
                updateLiveUnit(target, healthEvent)
            end
        end
    end
end)

local usage = "OwlUnitFrames: /owlframes config, /owlframes config on, /owlframes config off."

SLASH_OWLUNITFRAMES1 = "/owlframes"
SlashCmdList.OWLUNITFRAMES = function(message)
    if not settings then
        print("OwlUnitFrames: настройки ещё загружаются.")
        return
    end

    local command = message:match("^%s*(.-)%s*$"):lower():gsub("%s+", " ")
    if command == "" then
        showStatus()
        print(usage)
        return
    elseif command == "config" then
        settings.configMode = not settings.configMode
    elseif command == "config on" then
        settings.configMode = true
    elseif command == "config off" then
        settings.configMode = false
    else
        print(usage)
        return
    end

    applySettings()
    showStatus()
end
