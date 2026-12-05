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
local equipmentOptions = {}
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
-- Localized names cover every rank of these next-swing replacements.
local swingResetSpellIDs = {78, 845, 6807, 2973, 56815}
local swingMode, swordProc, slamStart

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
    makeCombatFeedback(button)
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

local function makeActionBarAnchor(relative, columns, rows, offset)
    local config = style.actionBars
    local anchor = CreateFrame("Frame", nil, UIParent)
    anchor:SetWidth(columns * config.buttonSize + (columns - 1) * config.gap)
    anchor:SetHeight(rows * config.buttonSize + (rows - 1) * config.gap)
    anchor:SetPoint("TOP", relative, "BOTTOM", 0, -offset)
    return anchor
end

local function positionNativeActionButtons(prefix, firstSlot, bars)
    local config = style.actionBars
    local step = config.buttonSize + config.gap
    for i = 1, 12 do
        local button = _G[prefix .. "Button" .. i]
        -- One ordered set of 36 slots, displayed as 7 + 7 + 11 + 11.
        local slot = firstSlot + i - 1
        local anchor, columns
        if slot <= 14 then
            anchor, columns = bars.main, 7
        elseif slot <= 25 then
            anchor, columns, slot = bars.bottomLeft, 11, slot - 14
        else
            anchor, columns, slot = bars.bottomRight, 11, slot - 25
        end
        -- Retain the native action page, visibility and handlers.
        -- This also preserves Blizzard bindings and the player's drag/drop slots.
        button:ClearAllPoints()
        button:SetWidth(config.buttonSize)
        button:SetHeight(config.buttonSize)
        button:SetPoint("TOPLEFT", anchor, "TOPLEFT",
            ((slot - 1) % columns) * step, -math.floor((slot - 1) / columns) * step)
    end
end

local function makePlayerActionBars()
    local config = style.actionBars
    local main = makeActionBarAnchor(player.resource, 7, 2, config.resourceOffset)
    local bottomLeft = makeActionBarAnchor(main, 11, 1, config.blockOffset)
    local bottomRight = makeActionBarAnchor(bottomLeft, 11, 1, config.gap)
    local bars = {main=main, bottomLeft=bottomLeft, bottomRight=bottomRight}
    positionNativeActionButtons("Action", 1, bars)
    -- Wrath uses separate native buttons for forms/stances, on the same binds.
    positionNativeActionButtons("BonusAction", 1, bars)
    positionNativeActionButtons("MultiBarBottomLeft", 13, bars)
    positionNativeActionButtons("MultiBarBottomRight", 25, bars)
    -- Blizzard's bonus-bar backdrop normally covers the regular buttons, even
    -- for empty form slots. After moving the buttons, use a secure parent gate
    -- instead. Mirror the actual bonus frame, including its combat transitions.
    local normal = CreateFrame("Frame", nil, ActionButton1:GetParent(), "SecureHandlerBaseTemplate")
    normal:SetAllPoints(normal:GetParent())
    -- Wrath's secure wrappers require an explicitly protected script target;
    -- the native bonus parent is only implicitly protected by its buttons.
    local bonusVisibility = CreateFrame("Frame", nil, BonusActionBarFrame, "SecureHandlerBaseTemplate")
    normal:WrapScript(bonusVisibility, "OnShow", "owner:Hide()")
    normal:WrapScript(bonusVisibility, "OnHide", "owner:Show()")
    for i = 1, 12 do _G["ActionButton" .. i]:SetParent(normal) end
    if BonusActionBarFrame:IsShown() then normal:Hide() end
    return bars
end

local function makeBindingOptions()
    local config = style.bindingUI
    local options = CreateFrame("Frame", "OwlUIOptionsPanel", UIParent)
    options.name = "Owl UI"
    options:Hide()
    options.title = makeLabel(options, 20)
    options.title:SetPoint("TOPLEFT", options, "TOPLEFT", config.inset, -config.inset)
    options.title:SetText("Owl UI")
    local overview = makeLabel(options, 12)
    overview:SetPoint("TOPLEFT",options,"TOPLEFT",config.inset,-60)
    overview:SetText("Выбери раздел настройки Owl UI в списке слева.")
    InterfaceOptions_AddCategory(options)
    options = CreateFrame("Frame", "OwlUIBindingOptionsPanel", UIParent)
    options.name, options.parent = "Настройка кнопок", "Owl UI"
    options:Hide()
    options.title = makeLabel(options,20)
    options.title:SetPoint("TOPLEFT",options,"TOPLEFT",config.inset,-config.inset)
    options.title:SetText("Owl UI")
    options.section = makeLabel(options, 16)
    options.section:SetPoint("TOPLEFT", options, "TOPLEFT", config.inset, -72)
    options.section:SetText("Настройка кнопок")
    local function button(parent, text, width)
        local control = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
        control:SetWidth(width or config.buttonWidth)
        control:SetHeight(config.buttonHeight)
        control:SetText(text)
        control:GetFontString():SetFont(style.media.healthFont, 12, "OUTLINE")
        return control
    end
    options.bindButton = button(options, "Настроить клавиши", 190)
    options.bindButton:SetPoint("TOPLEFT", options, "TOPLEFT", config.inset, -104)
    local help = makeLabel(options, 12)
    help:SetPoint("TOPLEFT", options, "TOPLEFT", config.inset, -144)
    help:SetWidth(style.equipmentUI.inputWidth)
    help:SetJustifyH("LEFT")
    help:SetText("Наведи курсор на кнопку панели и нажми нужную клавишу.\nНастройка доступна вне боя и транспорта.")
    InterfaceOptions_AddCategory(options)

    -- This unprotected layer captures input; native action buttons and their
    -- secure handlers stay untouched. Changes are staged until Save is clicked.
    local mode = CreateFrame("Frame", "OwlUIBindingMode", UIParent)
    mode:SetAllPoints(UIParent)
    mode:SetFrameStrata("TOOLTIP")
    mode:EnableMouse(true)
    mode:EnableMouseWheel(true)
    mode:EnableKeyboard(false)
    mode:Hide()
    mode.overlays = {}
    local active, applying, hovered, snapshot, pending, profile, observed
    local known, elapsed = {}, 0
    local dialog = CreateFrame("Frame", nil, mode)
    dialog:SetWidth(config.width)
    dialog:SetHeight(config.height)
    dialog:SetPoint("TOP", mode, "TOP", 0, -config.top)
    dialog:SetFrameLevel(mode:GetFrameLevel()+20)
    dialog:SetBackdrop({bgFile=style.media.white, edgeFile=style.media.white, edgeSize=1})
    dialog:SetBackdropColor(unpack(style.colors.track))
    dialog:SetBackdropBorderColor(1, 1, 1, .3)
    local title = makeLabel(dialog, 16)
    title:SetPoint("TOPLEFT", dialog, "TOPLEFT", config.inset, -12)
    title:SetText("Owl UI — назначение клавиш")
    mode.instructions = makeLabel(dialog, 12)
    mode.instructions:SetPoint("TOPLEFT", dialog, "TOPLEFT", config.inset, -36)
    mode.instructions:SetWidth(config.width - 2*config.inset)
    mode.instructions:SetJustifyH("LEFT")
    mode.instructions:SetText("Наведи курсор мыши на нужную ячейку панели:\n\nБинд - нажми нужную комбинацию или кнопку.\nОчистить - Esc.")
    mode.selectedText = makeLabel(dialog, 12)
    mode.selectedText:SetPoint("TOPLEFT", dialog, "TOPLEFT", config.inset, -100)
    mode.selectedText:SetWidth(config.width - 2*config.inset)
    mode.selectedText:SetJustifyH("LEFT")
    mode.selectedText:Hide()
    mode.status = makeLabel(dialog, 12)
    mode.status:SetPoint("TOPLEFT", dialog, "TOPLEFT", config.inset, -140)
    mode.status:SetWidth(config.width - 2*config.inset)
    mode.status:SetJustifyH("LEFT")
    mode.status:Hide()
    mode.saveButton = button(dialog, "Сохранить")
    mode.saveButton:SetPoint("BOTTOMLEFT", dialog, "BOTTOMLEFT", config.inset, 8)
    mode.cancelButton = button(dialog, "Отменить")
    mode.cancelButton:SetPoint("BOTTOM", dialog, "BOTTOM", 0, 8)
    mode.resetButton = button(dialog, "Сбросить все")
    mode.resetButton:SetPoint("BOTTOMRIGHT", dialog, "BOTTOMRIGHT", -config.inset, 8)

    local function readBindings()
        local result = {}
        for i = 1, GetNumBindings() do
            local command = GetBinding(i)
            if command and command:sub(1, 6) ~= "HEADER" then
                for _, key in ipairs({GetBindingKey(command)}) do result[key] = command end
            end
        end
        -- Dynamically bound CLICK/SPELL/ITEM/MACRO commands may not appear in
        -- GetNumBindings. Read every touched key directly for validation/rollback.
        for key in pairs(observed or {}) do
            local command = GetBindingAction(key)
            result[key] = command and command ~= "" and command or nil
        end
        return result
    end
    local function equal(left, right)
        for key, command in pairs(left) do if right[key] ~= command then return false end end
        for key, command in pairs(right) do if left[key] ~= command then return false end end
        return true
    end
    local function keysFor(command)
        local keys = {}
        for key, value in pairs(pending) do if value == command then keys[#keys+1] = key end end
        table.sort(keys)
        return keys
    end
    local function updateText()
        for _, overlay in ipairs(mode.overlays) do
            local keys = keysFor(overlay.command)
            local key = keys[1] or ""
            overlay.keyText:SetText((key:gsub("SHIFT%-", "S-"):gsub("CTRL%-", "C-"):gsub("ALT%-", "A-")))
        end
        if hovered then
            local keys = keysFor(hovered.command)
            for i, key in ipairs(keys) do keys[i] = GetBindingText(key, "KEY_") end
            mode.selectedText:SetText(hovered.label.."\nКлавиши: "..(#keys > 0 and table.concat(keys, ", ") or "не назначены"))
        else mode.selectedText:SetText("Наведи курсор на кнопку нужной панели.") end
    end
    local function finish(message)
        active, hovered = false, nil
        mode:EnableKeyboard(false)
        mode:Hide()
        snapshot, pending, observed = nil, nil, nil
        mode.status:SetText(message or "Назначения не изменены.")
    end
    local function input(key)
        if not active then return end
        if InCombatLockdown() or UnitHasVehicleUI("player") then finish("Режим закрыт без сохранения."); return end
        if key == "ESCAPE" then
            if not hovered then finish(); return end
            for old, command in pairs(pending) do if command == hovered.command then pending[old] = nil end end
            mode.status:SetText("Привязки кнопки очищены. Нажми «Сохранить» для применения.")
            updateText()
            return
        end
        if not hovered or key == "UNKNOWN" or key == "LSHIFT" or key == "RSHIFT" or key == "LCTRL"
            or key == "RCTRL" or key == "LALT" or key == "RALT" or key == "SHIFT" or key == "CTRL" or key == "ALT" then return end
        if key == "LeftButton" or key == "RightButton" then return end
        key = key == "MiddleButton" and "BUTTON3" or key:gsub("^Button(%d+)$", "BUTTON%1")
        if key == "BUTTON1" or key == "BUTTON2" then return end
        if IsShiftKeyDown() then key = "SHIFT-"..key end
        if IsControlKeyDown() then key = "CTRL-"..key end
        if IsAltKeyDown() then key = "ALT-"..key end
        if not observed[key] then
            if not snapshot[key] then
                local original = GetBindingAction(key)
                if original and original ~= "" then snapshot[key], pending[key] = original, original end
            end
            observed[key] = true
        end
        local previous = pending[key]
        pending[key] = hovered.command
        local message = GetBindingText(key, "KEY_").." → "..hovered.label
        if previous and previous ~= hovered.command then message = message.."; было: "..GetBindingText(previous, "BINDING_NAME_") end
        mode.status:SetText(message)
        updateText()
    end
    local function refreshTargets()
        for _, overlay in ipairs(mode.overlays) do
            local parent = overlay.source:GetParent()
            local visible = parent and parent:IsVisible() and (not overlay.form or overlay.index <= GetNumShapeshiftForms())
            if visible then overlay:Show() else overlay:Hide() end
        end
    end
    local function ensureTargets()
        for _, spec in ipairs({
            {"ActionButton", "ACTIONBUTTON", 12, "Основная панель"},
            {"BonusActionButton", "ACTIONBUTTON", 12, "Основная панель (форма)"},
            {"MultiBarBottomLeftButton", "MULTIACTIONBAR1BUTTON", 12, "Нижняя левая"},
            {"MultiBarBottomRightButton", "MULTIACTIONBAR2BUTTON", 12, "Нижняя правая"},
            {"MultiBarRightButton", "MULTIACTIONBAR3BUTTON", 12, "Правая панель"},
            {"MultiBarLeftButton", "MULTIACTIONBAR4BUTTON", 12, "Вторая правая панель"},
            {"ShapeshiftButton", "SHAPESHIFTBUTTON", 10, "Формы / стойки"},
            {"PetActionButton", "BONUSACTIONBUTTON", 10, "Питомец"},
        }) do
            for i = 1, spec[3] do
                local source = _G[spec[1]..i]
                if source and not known[source] then
                    local overlay = CreateFrame("Frame", nil, mode)
                    overlay.source, overlay.command = source, spec[2]..i
                    overlay.index, overlay.form = i, spec[1] == "ShapeshiftButton"
                    overlay.label = spec[4]..", кнопка "..i
                    overlay:SetAllPoints(source)
                    overlay:SetFrameLevel(mode:GetFrameLevel()+5)
                    overlay:SetBackdrop({bgFile=style.media.white, edgeFile=style.media.white, edgeSize=1})
                    overlay:SetBackdropColor(style.colors.track[1], style.colors.track[2], style.colors.track[3], .4)
                    overlay:SetBackdropBorderColor(1, 1, 1, .3)
                    overlay:EnableMouse(true)
                    overlay:EnableMouseWheel(true)
                    overlay.keyText = makeLabel(overlay, 9)
                    overlay.keyText:SetPoint("CENTER", overlay, "CENTER", 0, 0)
                    overlay:SetScript("OnEnter", function(self)
                        if not active then return end
                        hovered = self
                        self:SetBackdropBorderColor(1, 1, 1, 1)
                        updateText()
                    end)
                    local function leave(self)
                        self:SetBackdropBorderColor(1, 1, 1, .3)
                        if active and hovered == self then hovered = nil; updateText() end
                    end
                    overlay:SetScript("OnLeave", leave)
                    overlay:SetScript("OnHide", leave)
                    overlay:SetScript("OnMouseDown", function(_, mouse) input(mouse) end)
                    overlay:SetScript("OnMouseWheel", function(_, delta)
                        if delta ~= 0 then input(delta > 0 and "MOUSEWHEELUP" or "MOUSEWHEELDOWN") end
                    end)
                    known[source] = true
                    mode.overlays[#mode.overlays+1] = overlay
                end
            end
        end
    end
    options.bindButton:SetScript("OnClick", function()
        if active then return end
        if not player or InCombatLockdown() or UnitHasVehicleUI("player") then
            print("Owl UI: назначение клавиш доступно после загрузки, вне боя и транспорта.")
            return
        end
        InterfaceOptionsFrame:Hide()
        GameMenuFrame:Hide()
        observed = {}
        profile, snapshot = GetCurrentBindingSet(), readBindings()
        pending = {}; for key, command in pairs(snapshot) do pending[key] = command end
        active, hovered = true, nil
        ensureTargets()
        mode.status:SetText("Изменения применятся после «Сохранить». Профиль: "..(profile == 2 and "персонаж" or "общий"))
        mode:Show()
        mode:EnableKeyboard(true)
        refreshTargets()
        updateText()
    end)
    mode.saveButton:SetScript("OnClick", function()
        if not active then return end
        if InCombatLockdown() or UnitHasVehicleUI("player") then finish("Режим закрыт без сохранения."); return end
        if GetCurrentBindingSet() ~= profile or not equal(snapshot, readBindings()) then
            finish("Профиль или назначения изменились извне. Начни настройку заново.")
            return
        end
        local changed, included = {}, {}
        for key, command in pairs(snapshot) do if pending[key] ~= command then changed[#changed+1] = key; included[key] = true end end
        for key, command in pairs(pending) do if snapshot[key] ~= command and not included[key] then changed[#changed+1] = key end end
        table.sort(changed)
        if #changed == 0 then finish("Назначения не изменены."); return end
        applying = true
        local success = true
        for _, key in ipairs(changed) do if not SetBinding(key) then success = false; break end end
        if success then
            for _, key in ipairs(changed) do
                if pending[key] and not SetBinding(key, pending[key]) then success = false; break end
            end
        end
        if not success then
            for _, key in ipairs(changed) do SetBinding(key) end
            for _, key in ipairs(changed) do if snapshot[key] then SetBinding(key, snapshot[key]) end end
            applying = false
            if equal(snapshot, readBindings()) then
                mode.status:SetText("Клавиша не поддерживается. Назначения восстановлены. Esc над кнопкой — очистить, затем выбери другую клавишу.")
            else
                mode.status:SetText("Не удалось восстановить все назначения. Профиль не сохранён.")
            end
            return
        end
        SaveBindings(profile)
        applying = false
        finish("Назначения сохранены.")
    end)
    mode.cancelButton:SetScript("OnClick", function() if active then finish() end end)
    mode.resetButton:SetScript("OnClick", function()
        if not active then return end
        if InCombatLockdown() or UnitHasVehicleUI("player") then finish("Режим закрыт без сохранения."); return end
        local commands = {}
        for _, overlay in ipairs(mode.overlays) do commands[overlay.command] = true end
        for key, command in pairs(pending) do if commands[command] then pending[key] = nil end end
        mode.status:SetText("Привязки всех панелей очищены. Нажми «Сохранить» для применения.")
        updateText()
    end)
    mode:SetScript("OnKeyDown", function(_, key) input(key) end)
    mode:SetScript("OnKeyUp", function() end)
    mode:SetScript("OnMouseWheel", function() end)
    mode:SetScript("OnHide", function() if active then finish() end end)
    mode:SetScript("OnUpdate", function(_, delta)
        if not active then return end
        if InCombatLockdown() or UnitHasVehicleUI("player") then finish("Режим закрыт без сохранения."); return end
        elapsed = elapsed + delta
        if elapsed >= .1 then elapsed = 0; refreshTargets() end
    end)
    for _, event in ipairs({"PLAYER_REGEN_DISABLED", "UNIT_ENTERED_VEHICLE", "PLAYER_LEAVING_WORLD", "UPDATE_BINDINGS"}) do mode:RegisterEvent(event) end
    mode:SetScript("OnEvent", function(_, event, unit)
        if not active or applying or (event == "UNIT_ENTERED_VEHICLE" and unit ~= "player") then return end
        finish("Режим закрыт без сохранения: бой, транспорт или изменение назначений.")
    end)
end

local function configureBottomInterface()
    local row = CreateFrame("Frame", nil, UIParent)
    local config = style.bottomInterface
    local updating, formsDirty, formCount, xpWasVisible = false, true
    local names = {"CharacterMicroButton", "SpellbookMicroButton", "TalentMicroButton",
        "AchievementMicroButton", "QuestLogMicroButton", "SocialsMicroButton", "PVPMicroButton",
        "LFDMicroButton", "CollectionsMicroButton", "MainMenuMicroButton", "HelpMicroButton",
        "KeyRingButton", "CharacterBag3Slot", "CharacterBag2Slot", "CharacterBag1Slot",
        "CharacterBag0Slot", "MainMenuBarBackpackButton"}
    local artwork = {"MainMenuBarLeftEndCap", "MainMenuBarRightEndCap", "MainMenuBarPageNumber",
        "MainMenuBarMaxLevelBar", "MainMenuBarPerformanceBarFrame", "ActionBarUpButton", "ActionBarDownButton",
        "BonusActionBarTexture0", "BonusActionBarTexture1", "SlidingActionBarTexture0", "SlidingActionBarTexture1",
        "ShapeshiftBarLeft", "ShapeshiftBarMiddle", "ShapeshiftBarRight"}
    for i = 0, 3 do artwork[#artwork+1] = "MainMenuBarTexture"..i end

    -- Keep native parents alive for action pages, forms and vehicle visibility.
    MainMenuBar:EnableMouse(false)
    BonusActionBarFrame:EnableMouse(false)
    MainMenuBarMaxLevelBar:EnableMouse(false)
    if MainMenuBarPerformanceBarFrame then MainMenuBarPerformanceBarFrame:EnableMouse(false) end
    ActionBarUpButton:EnableMouse(false)
    ActionBarDownButton:EnableMouse(false)
    ShapeshiftBarFrame.ignoreFramePositionManager = true

    local function refresh()
        if updating then return end
        updating = true
        for _, name in ipairs(artwork) do
            local region = _G[name]
            if region then region:SetAlpha(0) end
        end
        -- Native reputation code supplies values/colors/text. Use its XP-style
        -- 13 UI presentation at every level, with reputation replacing XP.
        local height = MainMenuExpBar:GetHeight()
        MainMenuExpBar:ClearAllPoints()
        MainMenuExpBar:SetPoint("BOTTOM", UIParent, "BOTTOM", 0, 0)
        ReputationWatchBar:ClearAllPoints()
        ReputationWatchBar:SetPoint("BOTTOM", UIParent, "BOTTOM", 0, 0)
        ReputationWatchBar:SetHeight(height)
        if ReputationWatchBar:IsShown() then
            MainMenuExpBar:Hide()
            MainMenuExpBar.pauseUpdates = true
            ExhaustionTick:Hide()
            ReputationWatchStatusBar:SetHeight(height)
            ReputationWatchStatusBarText:ClearAllPoints()
            ReputationWatchStatusBarText:SetPoint("CENTER", ReputationWatchBarOverlayFrame, "CENTER", 0, 1)
            for i = 0, 3 do
                _G["ReputationWatchBarTexture"..i]:Hide()
                _G["ReputationXPBarTexture"..i]:Show()
            end
        elseif MainMenuExpBar:IsShown() and not xpWasVisible then
            ExhaustionTick_OnEvent(ExhaustionTick, "PLAYER_XP_UPDATE")
        end
        xpWasVisible = MainMenuExpBar:IsShown()
        local offset = (xpWasVisible or ReputationWatchBar:IsShown()) and height or 0
        row:ClearAllPoints()
        row:SetPoint("BOTTOMRIGHT", UIParent, "BOTTOMRIGHT", 0, offset)

        if not UnitHasVehicleUI("player") then
            local buttons, width, rowHeight = {}, 0, 1
            for _, name in ipairs(names) do
                local button = _G[name]
                -- Collections is optional; keyring visibility remains a WoW option.
                if button and ((name ~= "CollectionsMicroButton" and name ~= "KeyRingButton") or button:IsShown()) then
                    if name:match("MicroButton$") then
                        -- Recover the native template size before measuring the
                        -- row: competing anchors may have stretched a button.
                        button:ClearAllPoints()
                        button:SetWidth(config.menuWidth)
                        button:SetHeight(config.menuHeight)
                    end
                    buttons[#buttons+1] = button
                    width = width + button:GetWidth()
                    rowHeight = math.max(rowHeight, button:GetHeight())
                end
            end
            row:SetWidth(width + math.max(0, #buttons-1) * config.menuGap)
            row:SetHeight(rowHeight)
            for i = #buttons, 1, -1 do
                local button = buttons[i]
                button:ClearAllPoints()
                if i == #buttons then
                    button:SetPoint("BOTTOMRIGHT", row, "BOTTOMRIGHT", 0, 0)
                else
                    -- Match the native/WCollections BOTTOMLEFT anchor, so their
                    -- SetPoint replaces ours instead of adding an opposing edge.
                    button:SetPoint("BOTTOMLEFT", buttons[i+1], "BOTTOMLEFT", -button:GetWidth()-config.menuGap, 0)
                end
            end
        end

        -- Only form buttons are protected. Native XP/rep and utility controls
        -- remain responsive in combat; form geometry waits for regeneration.
        local count = GetNumShapeshiftForms()
        if not InCombatLockdown() and (formsDirty or count ~= formCount) then
            local size, gap = config.formSize, style.actionBars.gap
            local main = player.actionBars.main
            -- Share the second action row's bottom edge, retaining the HP's left edge.
            local x = -panelOffset + (main:GetWidth() - player:GetWidth()) / 2
            ShapeshiftBarFrame:ClearAllPoints()
            ShapeshiftBarFrame:SetPoint("BOTTOMLEFT", main, "BOTTOMLEFT", x, 0)
            ShapeshiftBarFrame:SetWidth(math.max(1, count * size + (count-1) * gap))
            ShapeshiftBarFrame:SetHeight(size)
            for i = 1, NUM_SHAPESHIFT_SLOTS do
                local button = _G["ShapeshiftButton"..i]
                button:ClearAllPoints()
                button:SetWidth(size)
                button:SetHeight(size)
                button:SetPoint("TOPLEFT", ShapeshiftBarFrame, "TOPLEFT", (i-1) * (size+gap), 0)
            end
            formsDirty, formCount = false, count
        end
        updating = false
    end

    for _, name in ipairs({"UIParent_ManageFramePositions", "ReputationWatchBar_Update", "UpdateMicroButtons",
        "VehicleMenuBar_MoveMicroButtons", "MainMenuBar_UpdateKeyRing"}) do hooksecurefunc(name, refresh) end
    hooksecurefunc("ShapeshiftBar_Update", function() formsDirty = true; refresh() end)
    for _, event in ipairs({"PLAYER_REGEN_ENABLED", "PLAYER_ENTERING_WORLD", "DISPLAY_SIZE_CHANGED", "CVAR_UPDATE"}) do
        row:RegisterEvent(event)
    end
    row:SetScript("OnEvent", refresh)
    ShapeshiftBar_Update()
    ReputationWatchBar_Update()
    refresh()
    return row
end

local function makeSwingBar()
    -- A sibling of the resource: melee remains available to units without power.
    local bar = CreateFrame("Frame", nil, player)
    bar:SetWidth(player.resource:GetWidth())
    bar:SetHeight(6)
    bar:SetPoint("BOTTOM", player.resource, "TOP", 0, 16)
    bar.fill = makeStatusBar(bar)
    renderStatusBar(bar.fill, 0, style.colors.swing)
    bar.durationText = makeLabel(bar.fill, 12)
    bar.durationText:SetPoint("BOTTOMLEFT", bar, "BOTTOMLEFT", 0, 0)
    bar.durationText:SetText("")
    bar.remainingText = makeLabel(bar.fill, 12)
    bar.remainingText:SetPoint("BOTTOMRIGHT", bar, "BOTTOMRIGHT", 0, 0)
    bar.remainingText:SetText("")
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
    -- Match Wrath's TargetFrame_CheckFaction, including shared-credit encounters.
    if not UnitPlayerControlled(unit) and UnitIsTapped(unit) and not UnitIsTappedByPlayer(unit)
        and not UnitIsTappedByAllThreatList(unit) then
        return style.colors.tapped
    end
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

local function formatSwingTime(seconds)
    if seconds <= 0 then return "0" end
    local tenths = math.max(1, math.floor(seconds * 10 + 0.5))
    -- Keep a literal dot on clients whose numeric locale uses a comma.
    return string.format("%d.%d", math.floor(tenths / 10), tenths % 10)
end

local function renderSwing(duration, remaining)
    local bar = player.swing
    remaining = math.max(0, math.min(remaining, duration))
    renderStatusBar(bar.fill, 1 - remaining / duration)
    bar.durationText:SetText(formatSwingTime(duration))
    bar.remainingText:SetText(formatSwingTime(remaining))
    bar:Show()
end

local function clearSwing(resetTracking)
    local bar = player.swing
    if resetTracking then swingMode, swordProc, slamStart = nil, nil, nil end
    bar.finishedAt = nil
    bar.durationText:SetText("")
    bar.remainingText:SetText("")
    if bar.started or bar:IsShown() then
        bar.started, bar.duration, bar.mode = nil, nil, nil
        renderStatusBar(bar.fill, 0)
        bar:Hide()
    end
end

local function swingSpeed(mode)
    local speed
    if mode == "ranged" then speed = UnitRangedDamage("player")
    else speed = UnitAttackSpeed("player") end
    if isAmount(speed) and speed > 0 then return speed end
end

local function canTrackSwing()
    return enteredWorld and player:IsVisible() and UnitExists("player")
end

local function updateSwing()
    local bar = player.swing
    if not bar.started then return end
    if not canTrackSwing() then clearSwing(true); return end
    -- Quartz freezes the melee display during Slam, rather than inventing a new deadline.
    if bar.mode == "melee" and slamStart then return end
    local now = GetTime()
    local remaining = bar.duration - (now - bar.started)
    if remaining > 0 then
        bar.finishedAt = nil
    elseif bar.finishedAt and now > bar.finishedAt then
        clearSwing()
        return
    else
        bar.finishedAt = bar.finishedAt or now
    end
    renderSwing(bar.duration, remaining)
end

local function startSwing(mode)
    local duration = canTrackSwing() and swingSpeed(mode)
    -- Unavailable API data cannot cancel an already confirmed running cycle.
    if not duration then return end
    local bar = player.swing
    bar.finishedAt = nil
    bar.started, bar.duration, bar.mode = GetTime(), duration, mode
    renderSwing(duration, duration)
end

local function updateSwingSpeed()
    local bar = player.swing
    -- Quartz updates the melee period on UNIT_ATTACK without moving its start time.
    -- Its separate ranged period is sampled when the shot is launched.
    if swingMode ~= "melee" or bar.mode ~= "melee" or not bar.started then return end
    local duration = swingSpeed("melee")
    if not duration then return end
    bar.duration = duration
    bar.durationText:SetText(formatSwingTime(duration))
    updateSwing()
end

local function swingCast(event, spell)
    local bar = player.swing
    local _, class = UnitClass("player")
    if class ~= "WARRIOR" or not spell or spell ~= GetSpellInfo(1464) then return end
    if event == "UNIT_SPELLCAST_START" then
        slamStart = GetTime()
    elseif event == "UNIT_SPELLCAST_SUCCEEDED" and slamStart then
        if bar.started and bar.mode == "melee" then bar.started = bar.started + GetTime() - slamStart end
        slamStart = nil
    elseif event == "UNIT_SPELLCAST_INTERRUPTED" then
        slamStart = nil
    end
    updateSwing()
end

local function swingCombatLog(_, event, sourceGUID, sourceName, sourceFlags, destGUID, destName, destFlags,
    spellID, spellName)
    -- The installed Quartz Swing module is the behavioral reference for 12340 events.
    if swingMode ~= "melee" then return end
    local guid = UnitGUID("player")
    if not guid then return end
    if event == "SPELL_EXTRA_ATTACKS" and sourceGUID == guid and spellName
        and spellName == GetSpellInfo(12281) then
        swordProc = true
    elseif sourceGUID == guid and (event == "SWING_DAMAGE" or event == "SWING_MISSED") then
        if swordProc then swordProc = nil else startSwing("melee") end
    elseif destGUID == guid and event == "SWING_MISSED" and spellID == "PARRY" then
        local bar = player.swing
        if bar.started and bar.mode == "melee" then
            bar.duration = bar.duration * 0.6
            updateSwing()
        end
    end
end

-- Player cast behavior follows Quartz 3.0.3.1 Player/CastBarTemplate/Latency/Interrupt.
local channelTickIDs = {[1120]=5, [689]=5, [5138]=5, [5740]=4, [740]=4, [16914]=10,
    [15407]=3, [48045]=5, [47540]=2, [5143]=5, [10]=5, [12051]=4, [1510]=6}
local previousPlayerCast
local playerCastSerial = 0
local playerCastSentAt, playerCastSentSpell

local function makeCastBar(parent, width)
    local iconSize, iconGap = 30, 4
    local bar = CreateFrame("Frame", nil, parent)
    bar:SetWidth(width - iconSize - iconGap)
    bar:SetHeight(24)
    bar.fill = makeStatusBar(bar)
    bar.lag = makeBarArtwork(bar.fill, "BACKGROUND")
    style.TintBarArtwork(bar.lag, unpack(style.colors.playerCast.latency))
    for _, patch in ipairs(bar.lag) do patch:SetAlpha(0.6); patch:Hide() end
    bar.nameText = makeLabel(bar.fill, 14)
    bar.nameText:SetPoint("LEFT", bar, "LEFT", 6, 0)
    bar.timeText = makeLabel(bar.fill, 12)
    bar.timeText:SetPoint("RIGHT", bar, "RIGHT", -6, 0)
    bar.spark = bar.fill:CreateTexture(nil, "OVERLAY")
    bar.spark:SetTexture(style.media.white)
    bar.spark:SetVertexColor(1, 1, 1, 0.8)
    bar.spark:SetWidth(1)
    local _, innerRadius = style.GetBarRadii(bar:GetHeight())
    bar.spark:SetHeight(bar:GetHeight() - 2 - 2 * innerRadius)
    bar.spark:Hide()
    bar.iconFrame = CreateFrame("Frame", nil, bar)
    bar.iconFrame:SetWidth(iconSize)
    bar.iconFrame:SetHeight(iconSize)
    bar.iconFrame:SetPoint("RIGHT", bar, "LEFT", -iconGap, 0)
    local backdrop = bar.iconFrame:CreateTexture(nil, "BACKGROUND")
    backdrop:SetTexture(style.media.white)
    backdrop:SetVertexColor(unpack(style.colors.track))
    backdrop:SetAllPoints(bar.iconFrame)
    bar.icon = bar.iconFrame:CreateTexture(nil, "ARTWORK")
    bar.icon:SetPoint("TOPLEFT", bar.iconFrame, "TOPLEFT", 1, -1)
    bar.icon:SetPoint("BOTTOMRIGHT", bar.iconFrame, "BOTTOMRIGHT", -1, 1)
    bar.tickCounts, bar.ticks = {}, {}
    for id, count in pairs(channelTickIDs) do
        local name = GetSpellInfo(id)
        if name then bar.tickCounts[name] = count end
    end
    bar.nameText:SetText("")
    bar.timeText:SetText("")
    bar:Hide()
    return bar
end

local function fitCastName(bar)
    local text = bar.rawName or ""
    local limit = math.max(0, bar:GetWidth() - 18 - (bar.timeReserve or 0))
    bar.nameText:SetText(text)
    local length = #text
    while bar.nameText:GetStringWidth() > limit and length > 0 do
        local first = length
        while first > 1 and text:byte(first) >= 128 and text:byte(first) <= 191 do first = first - 1 end
        length = first - 1
        bar.nameText:SetText(text:sub(1, length) .. "...")
    end
    if bar.nameText:GetStringWidth() > limit then bar.nameText:SetText("") end
end

local function setCastTicks(bar, count)
    local width, height = bar:GetWidth() - 2, bar:GetHeight() - 2
    bar.tickCount = count
    for i = 1, math.max(count, #bar.ticks) do
        local tick = bar.ticks[i]
        if i <= count then
            if not tick then
                tick = bar.fill:CreateTexture(nil, "OVERLAY")
                tick:SetTexture(style.media.white)
                tick:SetVertexColor(1, 1, 1, 0.5)
                tick:SetWidth(1)
                bar.ticks[i] = tick
            end
            tick:ClearAllPoints()
            tick:SetPoint("CENTER", bar.fill, "LEFT", math.min(width - 0.5, width * i / count), 0)
            -- The endpoint marker remains within the rounded cap.
            tick:SetHeight(i == count and height - 6 or height)
            tick:Show()
        elseif tick then tick:Hide() end
    end
end

local function hideCastLatency(bar)
    for _, patch in ipairs(bar.lag) do patch:Hide() end
    bar.lag.owner = nil -- Explicit hiding must invalidate the layout cache before reuse.
end

local function clearPlayerCast(resetTracking)
    local bar = player.castBar
    if resetTracking then
        previousPlayerCast, playerCastSentAt, playerCastSentSpell = nil, nil, nil
    elseif bar.state then
        previousPlayerCast = {serial=bar.serial, unit=bar.unit, spell=bar.spell, endedAt=GetTime()}
    end
    bar.state, bar.mode, bar.castID, bar.unit = nil, nil, nil, nil
    bar.spell, bar.rawName, bar.interruptSource = nil, nil, nil
    bar.finishedAt, bar.finishReason = nil, nil
    bar.timeReserve, bar.lastTimeText, bar.latencyFraction = 0, nil, nil
    bar.nameText:SetText("")
    bar.timeText:SetText("")
    hideCastLatency(bar)
    setCastTicks(bar, 0)
    bar.spark:Hide()
    bar.icon:SetTexture(nil)
    bar.icon:Hide()
    bar.iconFrame:Hide()
    renderStatusBar(bar.fill, 0)
    bar:SetAlpha(1)
    bar:Hide()
end

local function castTimeText(seconds, total)
    seconds = math.max(0, seconds)
    if seconds <= 10 or (total and seconds <= 60) then return formatSwingTime(seconds) end
    if seconds <= 60 then return string.format("%d", math.floor(seconds)) end
    if seconds <= 3600 then return string.format("%d:%02d", math.floor(seconds / 60), math.floor(seconds % 60)) end
    return string.format("%d:%02d", math.floor(seconds / 3600), math.floor(seconds % 3600 / 60))
end

local function readUnitCast(unit, channel)
    local name, rank, label, icon, startMS, endMS, trade, id, protected
    if channel then
        name, rank, label, icon, startMS, endMS, trade, protected = UnitChannelInfo(unit)
    else
        name, rank, label, icon, startMS, endMS, trade, id, protected = UnitCastingInfo(unit)
    end
    if not name or not isAmount(startMS) or not isAmount(endMS) or endMS <= startMS then return end
    return {spell=name, label=channel and name or (label or name), icon=icon,
        startTime=startMS/1000, endTime=endMS/1000, id=id, protected=protected, trade=trade}
end

local function drawPlayerCastLatency()
    local bar = player.castBar
    if not bar.latencyFraction then hideCastLatency(bar); return end
    local channel = bar.mode == "channel"
    local from, to = channel and 0 or 1 - bar.latencyFraction, channel and bar.latencyFraction or 1
    local _, radius = style.GetBarRadii(bar:GetHeight())
    for _, patch in ipairs(bar.lag) do patch:SetDrawLayer(channel and "OVERLAY" or "BACKGROUND") end
    layoutBarArtwork(bar.lag, bar.fill, 0, 0, bar:GetWidth()-2, bar:GetHeight()-2, radius, to, from)
end

local function renderCast(bar, now)
    local duration = bar.endTime - bar.startTime
    local remaining = math.max(0, math.min(duration, bar.endTime - now))
    local fraction = bar.mode == "channel" and remaining / duration or 1 - remaining / duration
    renderStatusBar(bar.fill, fraction, style.colors.playerCast[bar.mode])
    local text = castTimeText(remaining) .. " / " .. castTimeText(duration, true)
    if bar.delay ~= 0 then
        local color = style.colors.playerCast.failed
        local prefix = string.format("|cff%02x%02x%02x", math.floor(color[1]*255+.5),
            math.floor(color[2]*255+.5), math.floor(color[3]*255+.5))
        local signedDelay = bar.mode == "channel" and -bar.delay or bar.delay
        text = prefix .. (signedDelay < 0 and "-" or "+") .. formatSwingTime(math.abs(signedDelay)) .. "|r " .. text
    end
    if text ~= bar.lastTimeText then
        bar.timeText:SetText(text)
        bar.lastTimeText = text
        bar.timeReserve = math.max(bar.timeReserve or 0, bar.timeText:GetStringWidth())
        fitCastName(bar)
    end
    bar.spark:ClearAllPoints()
    bar.spark:SetPoint("CENTER", bar.fill, "LEFT", math.max(.5, math.min(bar:GetWidth()-2.5, (bar:GetWidth()-2)*fraction)), 0)
    bar.spark:Show()
end

local function beginPlayerCast(unit, channel, data, eventID, latencyOverride)
    local bar = player.castBar
    local latency = latencyOverride
    local sent = playerCastSentAt and (not playerCastSentSpell or playerCastSentSpell == data.spell)
    if latency == nil and sent then latency = math.max(0, GetTime() - playerCastSentAt) end
    if sent then
        playerCastSentAt, playerCastSentSpell = nil, nil
    end
    clearPlayerCast()
    playerCastSerial = playerCastSerial + 1
    bar.serial = playerCastSerial
    bar.unit, bar.spell, bar.rawName = unit, data.spell, data.label
    bar.mode = channel and "channel" or "cast"
    bar.state = bar.mode
    bar.startTime, bar.endTime = data.startTime, data.endTime
    bar.castID, bar.delay = data.id or eventID, 0
    if latency ~= nil then
        bar.latency = math.min(latency, bar.endTime - bar.startTime)
        bar.latencyFraction = bar.latency / (bar.endTime - bar.startTime)
    end
    if data.icon and data.icon ~= "Interface\\Icons\\Temp" then
        bar.icon:SetTexture(data.icon)
        bar.icon:Show()
        bar.iconFrame:Show()
    end
    setCastTicks(bar, channel and (bar.tickCounts[data.spell] or 0) or 0)
    drawPlayerCastLatency()
    renderCast(bar, GetTime())
    bar:Show()
end

local function finishCast(bar, reason)
    if bar.interruptSource then reason = "interrupted" end
    if not bar.state or (bar.state == "finished" and reason == "complete") then return end
    bar.state, bar.finishReason = "finished", reason
    bar.finishedAt = bar.finishedAt or GetTime()
    bar.timeReserve, bar.lastTimeText = 0, nil
    bar.timeText:SetText("")
    if reason == "interrupted" and bar.interruptSource then bar.rawName = "Прервано (" .. bar.interruptSource .. ")" end
    fitCastName(bar)
    renderStatusBar(bar.fill, reason == "complete" and (bar.mode == "cast" and 1 or 0) or 1,
        style.colors.playerCast[reason == "complete" and "complete" or "failed"])
    hideCastLatency(bar)
    setCastTicks(bar, 0)
    bar.spark:Hide()
end

local function updatePlayerCast()
    local bar = player.castBar
    if not bar.state or preview then return end
    local now = GetTime()
    if bar.state == "finished" then
        local alpha = 1 - (now - bar.finishedAt)
        if alpha <= 0 then clearPlayerCast() else bar:SetAlpha(math.min(1, alpha)) end
    elseif now > bar.endTime then finishCast(bar, "complete")
    else renderCast(bar, now) end
end

local function restorePlayerCast()
    local unit = UnitHasVehicleUI and UnitHasVehicleUI("player") and "vehicle" or "player"
    local data = readUnitCast(unit, false)
    if data then beginPlayerCast(unit, false, data)
    else
        data = readUnitCast(unit, true)
        if data then beginPlayerCast(unit, true, data) else clearPlayerCast() end
    end
end

local function previewPlayerCast()
    local now = GetTime()
    beginPlayerCast("player", true, {spell=GetSpellInfo(16914) or "Гроза", label="Гроза",
        icon=select(3, GetSpellInfo(16914)) or "Interface\\Icons\\Spell_Nature_Cyclone", startTime=now-5, endTime=now+5}, nil, .2)
end

local function playerCastLog(_, event, sourceGUID, sourceName, sourceFlags, destGUID, destName, destFlags,
    spellID, spellName, school, extraID, extraName)
    local bar = player.castBar
    if event ~= "SPELL_INTERRUPT" or not destGUID then return end
    local target
    if bar.state and extraName == bar.spell and destGUID == UnitGUID(bar.unit) then target = bar end
    local previous = previousPlayerCast
    if previous and previous.spell == extraName and destGUID == UnitGUID(previous.unit)
        and GetTime() - previous.endedAt <= 1 and (not target or target.state ~= "finished") then
        -- A late log for the retired same-name instance cannot decorate its replacement.
        target = previous
    end
    if not target then return end
    target.interruptSource = sourceName or "?"
    if target == bar and (bar.state == "finished" or not readUnitCast(bar.unit, bar.mode == "channel")) then
        finishCast(bar, "interrupted")
    end
end

local function playerCastEvent(event, unit, spell, rank, id)
    local bar = player.castBar
    if (event == "UNIT_ENTERED_VEHICLE" or event == "UNIT_EXITED_VEHICLE") and unit == "player" then
        clearPlayerCast(true)
        restorePlayerCast()
        return false
    end
    if unit ~= "player" and unit ~= "vehicle" then return false end
    if event == "UNIT_SPELLCAST_SENT" then
        playerCastSentAt, playerCastSentSpell = GetTime(), spell
        return true
    elseif event == "UNIT_SPELLCAST_START" or event == "UNIT_SPELLCAST_CHANNEL_START" then
        local channel = event == "UNIT_SPELLCAST_CHANNEL_START"
        local data = readUnitCast(unit, channel)
        if data then beginPlayerCast(unit, channel, data, id) end
        return channel
    end
    local terminal = event == "UNIT_SPELLCAST_STOP" or event == "UNIT_SPELLCAST_CHANNEL_STOP"
        or event == "UNIT_SPELLCAST_FAILED" or event == "UNIT_SPELLCAST_INTERRUPTED" or event == "UNIT_SPELLCAST_CHANNEL_INTERRUPTED"
    local delayed = event == "UNIT_SPELLCAST_DELAYED" or event == "UNIT_SPELLCAST_CHANNEL_UPDATE"
    if not terminal and not delayed then return false end
    local shared = event == "UNIT_SPELLCAST_INTERRUPTED"
    if not bar.state or bar.unit ~= unit or (spell and spell ~= bar.spell)
        or (id and bar.castID and id ~= bar.castID) then return not shared end
    if delayed then
        if bar.state == "finished" then return true end
        local data = readUnitCast(unit, bar.mode == "channel")
        if not data then return true end -- Keep the last confirmed identity/clock through a transient API gap.
        if data.spell ~= bar.spell or (data.id and bar.castID and data.id ~= bar.castID) then return true end
        bar.delay = bar.delay + (bar.mode == "cast" and (data.startTime - bar.startTime) or (bar.startTime - data.startTime))
        bar.startTime, bar.endTime = data.startTime, data.endTime
        renderCast(bar, GetTime())
    else
        local reason = event == "UNIT_SPELLCAST_FAILED" and "failed"
            or ((event == "UNIT_SPELLCAST_INTERRUPTED" or event == "UNIT_SPELLCAST_CHANNEL_INTERRUPTED") and "interrupted" or "complete")
        finishCast(bar, reason)
    end
    return not shared
end

-- Quartz Target restores its clock on PLAYER_TARGET_CHANGED. Keep target identity
-- separate from the player's SENT/latency and from the visibility of aura rows.
local targetCast = {serial=0}

function targetCast.clear(reset)
    local bar = target and target.castBar
    if not bar then return end
    if reset then targetCast.previous = nil
    elseif bar.state then
        targetCast.previous = {guid=bar.guid, spell=bar.spell, endedAt=GetTime()}
    end
    bar.state, bar.mode, bar.castID, bar.guid = nil, nil, nil, nil
    bar.spell, bar.rawName, bar.interruptSource, bar.pendingFinish = nil, nil, nil, nil
    bar.interruptCandidate = nil
    bar.finishedAt, bar.finishReason = nil, nil
    bar.timeReserve, bar.lastTimeText = 0, nil
    bar.nameText:SetText("")
    bar.timeText:SetText("")
    hideCastLatency(bar)
    setCastTicks(bar, 0)
    bar.spark:Hide()
    bar.icon:SetTexture(nil)
    bar.icon:Hide()
    bar.iconFrame:Hide()
    renderStatusBar(bar.fill, 0)
    bar:SetAlpha(1)
    bar:Hide()
end

function targetCast.read(channel)
    local guid = UnitGUID("target")
    if not guid or not UnitExists("target") or unitStatus("target") then return end
    local data = readUnitCast("target", channel)
    if data and guid == UnitGUID("target") then data.guid=guid; return data end
end

function targetCast.begin(channel, data)
    if data.guid ~= UnitGUID("target") then return end
    local bar = target.castBar
    local mode = channel and "channel" or "cast"
    if bar.state == mode and bar.guid == data.guid and bar.spell == data.spell
        and bar.startTime == data.startTime and (not data.id or not bar.castID or data.id == bar.castID) then
        -- START may be repeated through another unit token or arrive after target
        -- restoration. It cannot reset this clock or lend it an old event ID.
        bar.endTime = data.endTime
        renderCast(bar, GetTime())
        return
    end
    targetCast.clear()
    targetCast.serial = targetCast.serial + 1
    bar.serial, bar.guid, bar.unit = targetCast.serial, data.guid, "target"
    bar.mode = mode
    bar.state, bar.spell, bar.rawName = bar.mode, data.spell, data.label
    -- UnitChannelInfo has no cast ID in 12340; a unit event alone cannot bind
    -- an ID to the GUID selected when this API snapshot was obtained.
    bar.castID, bar.delay = data.id, 0
    bar.startTime, bar.endTime = data.startTime, data.endTime
    if data.icon and data.icon ~= "Interface\\Icons\\Temp" then
        bar.icon:SetTexture(data.icon); bar.icon:Show(); bar.iconFrame:Show()
    end
    setCastTicks(bar, channel and (bar.tickCounts[data.spell] or 0) or 0)
    renderCast(bar, GetTime())
    bar:Show()
end

function targetCast.restore()
    targetCast.clear(true)
    local data = targetCast.read(false)
    if data then targetCast.begin(false, data)
    else
        data = targetCast.read(true)
        if data then targetCast.begin(true, data) end
    end
end

function targetCast.queueFinish(reason)
    local bar = target.castBar
    local pending = bar.pendingFinish
    if not pending or pending.reason == "complete" or reason == "interrupted" then
        bar.pendingFinish = {reason=reason, serial=bar.serial}
    end
end

function targetCast.finish(reason)
    local bar = target.castBar
    local candidate = bar.interruptCandidate
    if not bar.interruptSource and candidate and candidate.serial == bar.serial and GetTime()-candidate.at <= 1
        and (reason == "interrupted" or (reason == "complete" and candidate.apiMissing and GetTime()<bar.endTime)) then
        bar.interruptSource = candidate.source
    end
    bar.pendingFinish = nil
    finishCast(bar, reason)
end

function targetCast.update()
    local bar = target.castBar
    if preview or not bar.state then return end
    if bar.guid ~= UnitGUID("target") or not UnitExists("target") or unitStatus("target") then
        targetCast.clear(true); return
    end
    local now = GetTime()
    if bar.pendingFinish then
        local pending = bar.pendingFinish
        -- An ID-less terminal event can belong to the unit selected previously.
        -- Keep checking this instance until its snapshot actually disappears;
        -- the client can retain it for more than one frame after cancellation.
        local data = targetCast.read(bar.mode == "channel")
        if bar.guid ~= UnitGUID("target") then targetCast.clear(true); return end
        if pending.serial ~= bar.serial then bar.pendingFinish = nil
        elseif not data then targetCast.finish(now >= bar.endTime and "complete" or pending.reason)
        elseif data.spell ~= bar.spell or data.startTime ~= bar.startTime
            or (data.id and bar.castID and data.id ~= bar.castID) then
            targetCast.restore(); return
        else bar.endTime = data.endTime
        end
    end
    if bar.state == "finished" then
        local alpha = 1 - (now - bar.finishedAt)
        if alpha <= 0 then targetCast.clear() else bar:SetAlpha(math.min(1, alpha)) end
    elseif now > bar.endTime then targetCast.finish("complete")
    else renderCast(bar, now) end
end

function targetCast.event(event, unit, spell, rank, id)
    if event == "PLAYER_TARGET_CHANGED" then targetCast.restore(); return end
    if type(unit) ~= "string" or (unit ~= "target" and not UnitIsUnit(unit, "target")) then return end
    local start = event == "UNIT_SPELLCAST_START" or event == "UNIT_SPELLCAST_CHANNEL_START"
    local delayed = event == "UNIT_SPELLCAST_DELAYED" or event == "UNIT_SPELLCAST_CHANNEL_UPDATE"
    local terminal = event == "UNIT_SPELLCAST_STOP" or event == "UNIT_SPELLCAST_CHANNEL_STOP"
        or event == "UNIT_SPELLCAST_FAILED" or event == "UNIT_SPELLCAST_INTERRUPTED"
        or event == "UNIT_SPELLCAST_CHANNEL_INTERRUPTED"
    if not start and not delayed and not terminal then return end
    local bar = target.castBar
    if bar.guid and bar.guid ~= UnitGUID("target") then targetCast.restore(); return end
    if start then
        local channel = event == "UNIT_SPELLCAST_CHANNEL_START"
        local data = targetCast.read(channel)
        if data and (not spell or spell == data.spell) then targetCast.begin(channel, data) end
        return
    end
    if not bar.state or (spell and spell ~= bar.spell) or (id and bar.castID and id ~= bar.castID) then return end
    if delayed then
        if bar.state == "finished" then return end
        local data = targetCast.read(bar.mode == "channel")
        if not data or data.spell ~= bar.spell or (data.id and bar.castID and data.id ~= bar.castID) then return end
        bar.delay = bar.delay + (bar.mode == "cast" and (data.startTime-bar.startTime) or (bar.startTime-data.startTime))
        bar.startTime, bar.endTime = data.startTime, data.endTime
        renderCast(bar, GetTime())
    else
        local reason = event == "UNIT_SPELLCAST_FAILED" and "failed"
            or ((event == "UNIT_SPELLCAST_INTERRUPTED" or event == "UNIT_SPELLCAST_CHANNEL_INTERRUPTED") and "interrupted" or "complete")
        if bar.state ~= "finished" then
            targetCast.queueFinish(reason)
            if not targetCast.read(bar.mode == "channel") then targetCast.finish(bar.pendingFinish.reason) end
        else targetCast.finish(reason) end
    end
end

function targetCast.log(_, event, sourceGUID, sourceName, sourceFlags, destGUID, destName, destFlags,
    spellID, spellName, school, extraID, extraName)
    local bar = target.castBar
    if event ~= "SPELL_INTERRUPT" or not destGUID or destGUID ~= UnitGUID("target") then return end
    if not bar.state or bar.guid ~= destGUID or bar.spell ~= extraName then return end
    local previous = targetCast.previous
    if bar.state ~= "finished" and previous and previous.guid == destGUID and previous.spell == extraName
        and GetTime()-previous.endedAt <= 1 then
        local data = targetCast.read(bar.mode == "channel")
        bar.interruptCandidate = {source=sourceName or "?", serial=bar.serial, at=GetTime(), apiMissing=not data}
        if not data and GetTime()<bar.endTime then targetCast.queueFinish("interrupted") end
        return
    end
    bar.interruptSource = sourceName or "?"
    if bar.state == "finished" or not targetCast.read(bar.mode == "channel") then targetCast.finish("interrupted") end
end

function targetCast.preview()
    targetCast.begin(false, {guid=UnitGUID("target"), spell="Стрела Тьмы", label="Стрела Тьмы",
        icon="Interface\\Icons\\Spell_Shadow_ShadowBolt", startTime=GetTime()-1.2, endTime=GetTime()+1.8})
end

local hookedCastQuartz
local function suppressNativePlayerCast()
    if CastingBarFrame then CastingBarFrame:UnregisterAllEvents(); CastingBarFrame:Hide() end
    if LibStub then
        local ace = LibStub("AceAddon-3.0", true)
        local quartz = ace and ace:GetAddon("Quartz3", true)
        for _, name in ipairs({"Player", "Target"}) do
            local module = quartz and quartz:GetModule(name, true)
            if module and module:IsEnabled() then quartz:DisableModule(name) end
            if quartz and hookedCastQuartz ~= quartz and module and type(module.ApplySettings) == "function" then
                hooksecurefunc(module, "ApplySettings", function() suppressNativePlayerCast() end)
            end
        end
        if quartz and hookedCastQuartz ~= quartz then
            hookedCastQuartz = quartz
            if type(quartz.ApplySettings) == "function" then
                hooksecurefunc(quartz, "ApplySettings", function() suppressNativePlayerCast() end)
            end
            if type(quartz.EnableModule) == "function" then
                hooksecurefunc(quartz, "EnableModule", function(_, name)
                    if name == "Player" or name == "Target" then suppressNativePlayerCast() end
                end)
            end
        end
    end
end

-- Aura IDs only. Reference: EventAlert 4.3.6 EventAlertSpellArray.lua (Interface 30300).
-- Item/set/enchant procs, passive talent IDs and reactive action availability are excluded.
local classProcAuras = {
    DEATHKNIGHT = {
        {important=true, ids={51124}}, -- Killing Machine
        {important=true, ids={59052}}, -- Rime
    },
    DRUID = {
        {important=true, ids={48517}}, -- Eclipse
        {important=true, ids={48518}}, -- Eclipse
        {ids={16886}}, -- Nature's Grace
        {important=true, ids={69369}}, -- Predator's Swiftness
        {ids={16870}}, -- Omen of Clarity
        {ids={48391}}, -- Owlkin Frenzy
        {ids={48505, 53199, 53200, 53201}}, -- Starfall, active duration (all Wrath ranks)
    },
    HUNTER = {
        {ids={53220}}, -- Improved Stead Shot
        {important=true, ids={56453}}, -- Lock and Load
        {ids={35098, 35099}}, -- Rapid Killing
    },
    MAGE = {
        {ids={12536}}, -- Arcane Concentration
        {ids={31643}}, -- Blazing Speed
        {important=true, ids={57761}}, -- Brain Freeze
        {important=true, ids={44544, 74396}}, -- Fingers of Frost
        {ids={54741}}, -- Firestarter
        {important=true, ids={48108}}, -- Hot Streak
        {ids={64343}}, -- Impact
        {important=true, ids={44401}}, -- Missile Barrage
    },
    PALADIN = {
        {important=true, ids={53489, 59578}}, -- Art of War
        {important=true, ids={53672, 54149}}, -- Infusion of Light
        {ids={31834}}, -- Light's Grace
        {ids={58597}}, -- Sacred Shield
    },
    PRIEST = {
        {important=true, ids={59887, 59888, 59889, 59890, 59891}}, -- Borrowed Time
        {ids={63724, 63725}}, -- Holy Concentration
        {ids={14743, 27828}}, -- Martyrdom
        {important=true, ids={63731, 63734, 63735}}, -- Serendipity
        {important=true, ids={33151}}, -- Surge of Light
    },
    ROGUE = {
    },
    SHAMAN = {
        {ids={16246}}, -- Elemental Focus
        {important=true, ids={53817}}, -- Maelstrom Weapon (Fifth stack)
        {ids={53390}}, -- Tital Waves
    },
    WARLOCK = {
        {important=true, ids={54274, 54276, 54277}}, -- Backdraft
        {important=true, ids={34936}}, -- Backlash
        {important=true, ids={63165, 63167}}, -- Decimation
        {important=true, ids={47283}}, -- Empowered Imp
        {ids={64368, 64370, 64371}}, -- Eradication
        {important=true, ids={47383, 71162, 71165}}, -- Molten Core
        {important=true, ids={17941}}, -- Nightfall
        {ids={63243, 63244}}, -- Pyroclasm
        {ids={63321}}, -- Glyph of Life Tap
    },
    WARRIOR = {
        {important=true, ids={46916}}, -- Bloodsurge
        {important=true, ids={52437}}, -- Sudden Death
        {important=true, ids={50227}}, -- Sword and Board
        {important=true, ids={60503}}, -- Taste for Blood
        {ids={58363}}, -- Glyph of Revenge
    },
}

local function clearPlayerProcs()
    local panel = player.procs
    for _, icon in ipairs(panel.icons) do
        icon.spellID, icon.expires = nil, nil
        icon.timeText:SetText(""); icon.countText:SetText("")
        for _, patch in ipairs(icon.glow) do patch:Hide() end
        icon:Hide()
    end
    panel:Hide()
end

local function makePlayerProcIcon(panel)
    local icon = CreateFrame("Frame", nil, panel)
    icon.glow = makeBarArtwork(icon, "BACKGROUND", "glow")
    for _, patch in ipairs(icon.glow) do
        patch:SetBlendMode("ADD"); patch:SetAlpha(style.playerProcs.glowAlpha)
    end
    style.TintBarArtwork(icon.glow, unpack(style.colors.procGlow))
    local background = icon:CreateTexture(nil, "BORDER")
    background:SetTexture(style.media.white)
    background:SetVertexColor(unpack(style.colors.track))
    background:SetAllPoints(icon)
    icon.image = icon:CreateTexture(nil, "ARTWORK")
    icon.image:SetPoint("TOPLEFT", icon, "TOPLEFT", 1, -1)
    icon.image:SetPoint("BOTTOMRIGHT", icon, "BOTTOMRIGHT", -1, 1)
    icon.image:SetTexCoord(0.07, 0.93, 0.07, 0.93)
    icon.timeText = makeLabel(icon, style.playerProcs.timeFontSize)
    icon.timeText:SetPoint("CENTER", icon, "CENTER", 0, 0)
    icon.countText = makeLabel(icon, style.playerProcs.countFontSize)
    icon.countText:SetPoint("TOPRIGHT", icon, "TOPRIGHT", -1, -1)
    return icon
end

local function makePlayerProcPanel()
    local panel = CreateFrame("Frame", nil, player)
    panel:SetWidth(player.resource:GetWidth())
    panel:SetHeight(style.playerProcs.importantSize)
    panel:SetPoint("BOTTOMLEFT", player.castBar.iconFrame, "TOPLEFT", 0, style.playerProcs.offset)
    panel.centered = true
    panel.icons = {}
    local _, class = UnitClass("player")
    for i = 1, #(classProcAuras[class] or {}) do
        panel.icons[i] = makePlayerProcIcon(panel)
        panel.icons[i]:Hide()
    end
    panel:Hide()
    return panel
end

local function procTimeText(remaining)
    if remaining < 10 then
        local tenths = math.max(1, math.ceil(remaining * 10 - 0.000001))
        return string.format("%d.%d", math.floor(tenths / 10), tenths % 10)
    elseif remaining < 600 then
        return tostring(math.ceil(remaining))
    end
    return tostring(math.ceil(remaining / 60)) .. "m"
end

local function layoutProcPanel(panel)
    local config = style.playerProcs
    local rows = {{icons={}, width=0, height=0}}
    for _, icon in ipairs(panel.icons) do
        if icon:IsShown() then
            local size = (icon.important or icon.large) and config.importantSize or config.normalSize
            local row = rows[#rows]
            if row.width > 0 and row.width + config.gap + size > panel:GetWidth() then
                row = {icons={}, width=0, height=0}
                rows[#rows+1] = row
            end
            icon:SetWidth(size); icon:SetHeight(size)
            row.width = row.width + (row.width>0 and config.gap or 0) + size
            row.height = math.max(row.height,size)
            row.icons[#row.icons+1] = icon
        end
    end
    local y, visible = 0, 0
    for _, row in ipairs(rows) do
        local x = panel.rightToLeft and panel:GetWidth() or (panel.centered and (panel:GetWidth()-row.width)/2 or 0)
        for _, icon in ipairs(row.icons) do
            local size = icon:GetWidth()
            if panel.rightToLeft then x=x-size end
            icon:ClearAllPoints()
            icon:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", x, y)
            layoutBarArtwork(icon.glow, icon, -config.glowExtent, config.glowExtent,
                size + 2 * config.glowExtent, size + 2 * config.glowExtent, config.glowExtent)
            for _, patch in ipairs(icon.glow) do
                if icon.important or icon.large or icon.ready then patch:Show() else patch:Hide() end
            end
            x = panel.rightToLeft and (x-config.gap) or (x+size+config.gap)
            visible = visible+1
        end
        y = y + row.height + config.gap
    end
    panel:SetHeight(math.max(1, y-config.gap))
    if visible > 0 then panel:Show() else panel:Hide() end
end

local function updatePlayerProcTimers()
    local panel, expired = player.procs, false
    for _, icon in ipairs(panel.icons) do
        if icon:IsShown() then
            local remaining = preview and icon.previewRemaining or (icon.expires - GetTime())
            if remaining <= 0 then
                icon:Hide()
                for _, patch in ipairs(icon.glow) do patch:Hide() end
                icon.spellID, icon.expires = nil, nil
                icon.timeText:SetText(""); icon.countText:SetText("")
                expired = true
            else
                icon.timeText:SetText(procTimeText(remaining))
            end
        end
    end
    if expired then layoutProcPanel(panel) end
end

local function showPlayerProcs(active)
    local panel = player.procs
    clearPlayerProcs()
    table.sort(active, function(a, b)
        if a.important ~= b.important then return a.important end
        return a.order < b.order
    end)
    for i, aura in ipairs(active) do
        local icon = panel.icons[i]
        if not icon then icon = makePlayerProcIcon(panel); panel.icons[i] = icon end
        icon.spellID, icon.expires, icon.important = aura.id, aura.expires, aura.important
        icon.previewRemaining = aura.remaining
        icon.image:SetTexture(aura.texture)
        icon.countText:SetText(aura.count and aura.count > 1 and tostring(aura.count) or "")
        icon:Show()
    end
    updatePlayerProcTimers()
    layoutProcPanel(panel)
end

local function refreshPlayerProcs()
    if not enteredWorld then clearPlayerProcs(); return end
    local _, class = UnitClass("player")
    local definitions = classProcAuras[class] or {}
    if preview then
        local active = {}
        for order, entry in ipairs(definitions) do
            local _, _, texture = GetSpellInfo(entry.ids[1])
            if texture then
                active[#active + 1] = {id=entry.ids[1], important=entry.important == true, order=order,
                    remaining=entry.important and 12 or 4.5, texture=texture, count=order == 2 and 2 or 0}
            end
            if #active == 5 then break end
        end
        showPlayerProcs(active)
        return
    end
    if UnitIsDead("player") or UnitIsGhost("player") or not UnitIsConnected("player") then
        clearPlayerProcs(); return
    end
    local lookup, found = {}, {}
    for order, entry in ipairs(definitions) do
        for rank, id in ipairs(entry.ids) do lookup[id] = {entry=entry, order=order, rank=rank} end
    end
    for index = 1, 40 do
        local name, _, texture, count, _, duration, expires, caster, _, _, id = UnitBuff("player", index)
        if not name then break end
        local match = lookup[id]
        if match and texture and caster and UnitIsUnit(caster, "player")
            and isAmount(duration) and duration > 0 and isAmount(expires) and expires > GetTime() then
            local previous = found[match.order]
            if not previous or match.rank < previous.rank then
                found[match.order] = {id=id, texture=texture, expires=expires,
                    count=isAmount(count) and count or 0, important=match.entry.important == true,
                    order=match.order, rank=match.rank}
            end
        end
    end
    local active = {}
    for _, aura in pairs(found) do active[#active + 1] = aura end
    showPlayerProcs(active)
end

-- Equipped-source facts: darhanger/LibInternalCooldowns-1-1 Data.lua, blob 4e2b078.
-- Implemented locally without installing its API hooks. Database ICDs are estimates.
local equipmentProcData = {
    [47816]={items={38257}}, -- Strike of the Seas: active Spell Power; use the slot's native CD
    [64411]={items={46017}, icd=45},
    [60065]={items={44914,40684,49074}, icd=45},
    [60488]={items={40373}, icd=15},
    [64713]={items={45518}, icd=45},
    [60064]={items={44912,40682,49706}, icd=45},
    [67703]={items={47303,47115}, icd=45},
    [67708]={items={47303,47115}, icd=45},
    [67772]={items={47464,47131}, icd=45},
    [67773]={items={47464,47131}, icd=45},
    [75456]={items={54590}, icd=45},
    [75458]={items={54569}, icd=45},
    [75473]={items={54588}, icd=45},
    [75466]={items={54572}, icd=45},
    [75480]={items={54591}, icd=45},
    [75477]={items={54571}, icd=45},
    [72416]={items={50398,50397}, icd=60},
    [72412]={items={50402,50401,52572,52571}, icd=60},
    [72418]={items={50399,50400}, icd=60},
    [72414]={items={50404,50403}, icd=60},
    [71485]={items={50362}, icd=105},
    [71492]={items={50362}, icd=105},
    [71486]={items={50362}, icd=105},
    [71484]={items={50362}, icd=105},
    [71491]={items={50362}, icd=105},
    [71487]={items={50362}, icd=105},
    [71556]={items={50363}, icd=105},
    [71560]={items={50363}, icd=105},
    [71558]={items={50363}, icd=105},
    [71561]={items={50363}, icd=105},
    [71559]={items={50363}, icd=105},
    [71557]={items={50363}, icd=105},
    [71403]={items={50198}, icd=45},
    [71610]={items={50359}, icd=45},
    [71633]={items={50352}, icd=45},
    [71601]={items={50353}, icd=45},
    [71584]={items={50358}, icd=45},
    [71401]={items={50342}, icd=45},
    [71605]={items={50360}, icd=100},
    [71636]={items={50365}, icd=100},
    [71541]={items={50343}, icd=45},
    [71641]={items={50366}, icd=45},
    [71639]={items={50349}, icd=45},
    [71644]={items={50348}, icd=45},
    [67117]={items={48501,48502,48503,48504,48505,48472,48474,48476,48478,48480,48491,48492,48493,48494,48495,48496,48497,48498,48499,48500,48486,48487,48488,48489,48490,48481,48482,48483,48484,48485}, icd=45, pieces=2},
    [64861]={items={46145,46144,46143,46142,46141,45364,45363,45362,45361,45360}, icd=45, pieces=4},
    [64868]={items={46134,46133,46132,46130,46129,46131,45369,45368,45367,45365}, icd=45, pieces=2},
    [64739]={items={45535}, icd=45},
    [67671]={items={47214}, icd=45},
    [67669]={items={47213}, icd=45},
    [64772]={items={45609}, icd=45},
    [65024]={items={46038}, icd=45},
    [60443]={items={40371}, icd=45},
    [64790]={items={45522}, icd=45},
    [60203]={items={42990}, icd=45},
    [60494]={items={40255}, icd=45},
    [60492]={items={39229}, icd=45},
    [60530]={items={40258}, icd=45},
    [60437]={items={40256}, icd=45},
    [49623]={items={37835}, icd=45},
    [65019]={items={45931}, icd=45},
    [64741]={items={45490}, icd=45},
    [65014]={items={45286}, icd=45},
    [65003]={items={45929}, icd=45},
    [60538]={items={40382}, icd=45},
    [58904]={items={43573}, icd=45},
    [60062]={items={40685,49078}, icd=45},
    [64765]={items={45507}, icd=45},
    [51353]={items={38358}, icd=10},
    [60218]={items={37220}, icd=45},
    [60479]={items={37660}, icd=45},
    [51348]={items={38359}, icd=10},
    [63250]={items={45131,45219}, icd=45},
    [60302]={items={37390}, icd=45},
    [54808]={items={40865}, icd=60},
    [60483]={items={37264}, icd=45},
    [52424]={items={38675}, icd=45},
    [55018]={items={40767}, icd=60},
    [52419]={items={38674}, icd=30},
    [60520]={items={37657}, icd=45},
    [60307]={items={37064}, icd=45},
    [60233]={items={44253,44254,44255,42987}, icd=45},
    [60235]={items={44253,44254,44255,42987}, icd=45},
    [60229]={items={44253,44254,44255,42987}, icd=45},
    [60234]={items={44253,44254,44255,42987}, icd=45},
    [35087]={items={29309}, icd=60},
    [35084]={items={29305}, icd=60},
    [35081]={items={29301}, icd=60},
    [35078]={items={29297}, icd=60},
    [45040]={items={34427}, icd=45},
    [37656]={items={32496}, icd=50},
    [37198]={items={30447}, icd=45},
    [37174]={items={30450}, icd=30},
    [38324]={items={30619}, icd=15},
    [38348]={items={30626}, icd=45},
    [42084]={items={30627}, icd=45},
    [37243]={items={30663}, icd=40},
    [34775]={items={28830}, icd=20},
    [45055]={items={34470}, icd=15},
    [45053]={items={34472}, icd=45},
    [33370]={items={28190,27683}, icd=45},
    [34321]={items={28418}, icd=45},
    [33649]={items={28034}, icd=50},
    [41263]={items={32771}, icd=10},
    [41261]={items={32770}, icd=10},
    [37658]={items={28785}, icd=2.5},
    [33523]={items={27922,27924,27926,27927}, icd=25},
    [23684]={items={19288}, icd=45},
    [22600]={items={18168}, icd=1},
    [55637]={enchant=3722, slots={15}, icd=45},
    [55775]={enchant=3730, slots={15}, icd=45},
    [55767]={enchant=3728, slots={15}, icd=45},
    [59626]={enchant=3790, slots={16,17}, icd=35},
    [59625]={enchant=3790, slots={16,17}, icd=35},
    [23454]={gem=25899, icd=45},
    [55341]={gem=41385, icd=90},
    [18803]={gem=25893, icd=45},
    [32845]={gem=25898, icd=45},
    [39959]={gem=32410, icd=45},
    [55379]={gem=41400, icd=45},
    [55382]={gem=41401, icd=15}, -- Insightful Earthsiege, present in the installed TMW data
    [32848]={gem=25901, icd=15}, -- Insightful Earthstorm
    -- These procs have no verified ICD; only their actual active aura is shown.
    [59620]={enchant=3789, slots={16,17}}, -- Berserking
    [28093]={enchant=2673, slots={16,17}}, -- Mongoose
    [13907]={enchant=912, slots={16,17}}, -- Demonslaying
}

local function clearEquipmentProcs()
    local panel = player.equipmentProcs
    for _, icon in ipairs(panel.icons) do
        icon:Hide(); icon.timeText:SetText(""); icon.countText:SetText("")
        icon.spellID, icon.sourceKey = nil, nil
        icon.ready = nil
        for _, patch in ipairs(icon.glow) do patch:Hide() end
    end
    panel:Hide()
end

local function makeEquipmentProcPanel()
    local panel = CreateFrame("Frame", nil, player)
    panel:SetWidth(player.resource:GetWidth()); panel:SetHeight(30)
    panel:SetPoint("BOTTOMRIGHT", player.procs, "BOTTOMLEFT", -panelOffset+player:GetWidth(), 0)
    panel.rightToLeft = true
    panel.icons, panel.sources, panel.bySpell = {}, {}, {}
    -- Reserve the preview objects too, so switching config never allocates frames.
    for i=1,3 do panel.icons[i] = makePlayerProcIcon(panel); panel.icons[i]:Hide() end
    panel:Hide()
    return panel
end

local function rebuildEquipmentSources()
    local panel = player.equipmentProcs
    local previous = {}
    for _, source in ipairs(panel.sources) do previous[source.key]=source end
    panel.sources, panel.bySpell, panel.byName = {}, {}, {}
    local slots, validKeys = {}, {}
    local function addSource(key, slot, id, native)
        local source = {key=key, slot=slot, itemID=id, native=native,
            texture=GetInventoryItemTexture("player", slot)}
        if previous[key] then source.nativeCooldownEnd=previous[key].nativeCooldownEnd end
        local saved = settings.gearCooldowns[key]
        if type(saved) == "table" and isAmount(saved.expires) then
            source.cooldownKnown = true
            if saved.expires > time() then source.cooldownEnd = GetTime()+saved.expires-time() end
            source.cooldownDuration = isAmount(saved.duration) and saved.duration>0 and saved.duration or nil
            source.cooldownCause = saved.cause
        end
        validKeys[key] = true
        panel.sources[#panel.sources+1] = source
        return source
    end
    local function bind(id, source, data)
        panel.bySpell[id] = panel.bySpell[id] or {}
        source.icds = source.icds or {}
        if data then source.icds[id] = data.icd end
        for _, existing in ipairs(panel.bySpell[id]) do if existing == source then return end end
        panel.bySpell[id][#panel.bySpell[id]+1] = source
    end
    for slot=1,19 do
        local link = GetInventoryItemLink("player",slot)
        local id, enchant
        if link then id, enchant = link:match("item:(%d+):(%d+)") end
        if id then
            id, enchant = tonumber(id), tonumber(enchant)
            local source = addSource("item:"..slot..":"..id,slot,id,true)
            slots[slot] = {id=id, enchant=enchant, source=source, link=link}
            local useName, useSpell = GetItemSpell(id)
            source.useSpellName = useName
            if useSpell then bind(useSpell,source) end
            -- Engineering use spell and buff ID can differ. The timer always comes from the slot API.
            if enchant == 3604 then bind(54758,source) end -- Hyperspeed Acceleration
            if enchant == 3606 then bind(54861,source) end -- Nitro Boosts
        end
    end
    for id, data in pairs(equipmentProcData) do
        if data.items then
            local matching = {}
            for slot, gear in pairs(slots) do
                for _, item in ipairs(data.items) do
                    if gear.id == item then matching[#matching+1] = gear.source; break end
                end
            end
            if data.pieces then
                if #matching >= data.pieces then
                    table.sort(matching,function(a,b) return a.slot < b.slot end)
                    bind(id,addSource("set:"..id,matching[1].slot,matching[1].itemID,false),data)
                end
            else
                for _, source in ipairs(matching) do bind(id,source,data) end
            end
        elseif data.enchant then
            for _, slot in ipairs(data.slots) do
                local gear = slots[slot]
                if gear and gear.enchant == data.enchant then
                    local key = "enchant:"..slot..":"..gear.id..":"..data.enchant
                    local source
                    for _, candidate in ipairs(panel.sources) do if candidate.key == key then source=candidate; break end end
                    bind(id,source or addSource(key,slot,gear.id,false),data)
                end
            end
        elseif data.gem and slots[1] then
            for socket=1,3 do
                local _, link = GetItemGem(slots[1].link,socket)
                if link and tonumber(link:match("item:(%d+)")) == data.gem then
                    bind(id,addSource("gem:"..slots[1].id..":"..data.gem,1,slots[1].id,false),data)
                    break
                end
            end
        end
    end
    equipmentOptions.apply(panel, slots, addSource, bind)
    -- A manual name can also match an exact built-in spell ID. Share candidates
    -- before collapsing so neither index silently attributes a shared effect.
    for name, named in pairs(panel.byName) do
        local merged, seen, ids, identity = {},{},{},nil
        local function include(matching)
            for _, source in ipairs(matching) do
                if not seen[source] then seen[source]=true; merged[#merged+1]=source end
            end
        end
        include(named)
        for _, source in ipairs(panel.sources) do
            if source.native and not source.explicitAura and source.useSpellName==name then include({source}) end
        end
        for id, matching in pairs(panel.bySpell) do
            if (panel.observedNames and panel.observedNames[id] or GetSpellInfo(id))==name then
                include(matching); ids[#ids+1]=id
                identity=identity and math.min(identity,id) or id
            end
        end
        merged.identity=identity or name
        panel.byName[name]=merged
        for _,id in ipairs(ids) do panel.bySpell[id]=merged end
    end
    for key in pairs(settings.gearCooldowns) do
        local saved=settings.gearCooldowns[key]
        if not validKeys[key] and (type(saved)~="table" or not isAmount(saved.expires) or saved.expires<=time()) then
            settings.gearCooldowns[key] = nil
        end
    end
    -- Several equipped sources for one spell cannot be attributed by CLEU.
    -- Keep one active effect visible, but do not guess an individual weapon's ICD.
    local collapsed = {}
    local function collapse(index, id, matching)
        if collapsed[matching] then index[id]={collapsed[matching]}; return end
        if #matching > 1 then
            local custom
            for _, original in ipairs(matching) do
                if original.custom then custom = true end
            end
            local source = addSource("ambiguous:"..(matching.identity or id),matching[1].slot,matching[1].itemID,false)
            source.ambiguous, source.custom = true, custom
            source.members = matching
            for _,original in ipairs(matching) do original.group=source end
            collapsed[matching] = source
            index[id] = {source}
        end
    end
    for id, matching in pairs(panel.bySpell) do collapse(panel.bySpell,id,matching) end
    for name, matching in pairs(panel.byName) do collapse(panel.byName,name,matching) end
end

-- Item metadata can become available after login/equipment setup. Rebuild only
-- the small use-spell indexes on aura refresh, without restarting saved ICDs.
local function refreshEquipmentUseSpells()
    local panel = player.equipmentProcs
    panel.useBySpell, panel.useByName = {},{}
    local regroup
    local function add(index,key,source)
        if not key then return end
        index[key] = index[key] or {}
        index[key][#index[key]+1] = source
    end
    for _, source in ipairs(panel.sources) do
        if source.native then
            local name, id = GetItemSpell(source.itemID)
            source.useKnown = (type(name)=="string" and name~="") or type(id)=="number"
            -- A provisional passive estimate must not mask a newly resolved
            -- on-use cooldown. Confirmed catalogue ICDs remain independent.
            if source.useKnown and (source.cooldownCause=="equip"
                or source.custom and source.cooldownKnown and not equipmentOptions.procDuration(source,source.manualAuraID)) then
                source.cooldownEnd, source.cooldownDuration, source.cooldownKnown, source.cooldownCause = nil,nil,nil,nil
                settings.gearCooldowns[source.key] = nil
            end
            if not source.explicitAura then
                if type(name)=="string" and name~="" then add(panel.useByName,name,source) end
                if type(id)=="number" then add(panel.useBySpell,id,source) end
                local named = panel.byName[name]
                if named and named[1]~=source and source.group~=named[1] then regroup=true end
            end
        end
    end
    if regroup then rebuildEquipmentSources(); refreshEquipmentUseSpells() end
end

-- Independent state grids: CD/ready at the left HP edge, active buffs at the right.
-- The same pooled icon/source moves between them; it is never drawn twice.
local function layoutEquipmentProcs()
    local panel, config = player.equipmentProcs,style.playerProcs
    local width = (panel:GetWidth()-config.equipmentGap)/2
    local grids = {{rows={{icons={},width=0,height=0}}},{rows={{icons={},width=0,height=0}}}}
    local count, height = 0,0
    for _, icon in ipairs(panel.icons) do
        if icon:IsShown() then
            local grid = grids[icon.large and 2 or 1]
            local size = icon.large and config.importantSize or config.normalSize
            local row = grid.rows[#grid.rows]
            if row.width>0 and row.width+config.gap+size>width then
                row={icons={},width=0,height=0}; grid.rows[#grid.rows+1]=row
            end
            icon:SetWidth(size); icon:SetHeight(size)
            row.width=row.width+(row.width>0 and config.gap or 0)+size
            row.height=math.max(row.height,size)
            row.icons[#row.icons+1]=icon
            count=count+1
        end
    end
    for index, grid in ipairs(grids) do
        local y=0
        for _, row in ipairs(grid.rows) do
            local x=index==2 and panel:GetWidth() or row.width
            for _, icon in ipairs(row.icons) do
                local size=icon:GetWidth()
                x=x-size
                icon:ClearAllPoints()
                icon:SetPoint("BOTTOMLEFT",panel,"BOTTOMLEFT",x,y)
                layoutBarArtwork(icon.glow,icon,-config.glowExtent,config.glowExtent,
                    size+2*config.glowExtent,size+2*config.glowExtent,config.glowExtent)
                for _, patch in ipairs(icon.glow) do
                    if icon.large or icon.ready then patch:Show() else patch:Hide() end
                end
                x=x-config.gap
            end
            y=y+row.height+config.gap
        end
        height=math.max(height,y-config.gap)
    end
    panel:SetHeight(math.max(1,height))
    if count>0 then panel:Show() else panel:Hide() end
end

function equipmentOptions.remaining(source)
    local remaining
    if source.native then
        local start, duration, enabled = GetInventoryItemCooldown("player",source.slot)
        if enabled == 1 and isAmount(start) and isAmount(duration) and duration > 1.5 then
            source.nativeCooldownEnd = start+duration
        elseif enabled==1 and isAmount(start) and duration==0 and source.useKnown
            and (not source.nativeCooldownEnd or source.nativeCooldownEnd<=GetTime()) then
            source.nativeCooldownEnd = GetTime()
        end
        if source.nativeCooldownEnd then remaining=source.nativeCooldownEnd-GetTime() end
    end
    if source.cooldownKnown or source.cooldownEnd then
        remaining = math.max(remaining or 0,(source.cooldownEnd or GetTime())-GetTime())
    end
    return remaining
end

local function renderEquipmentProcs()
    local panel = player.equipmentProcs
    equipmentOptions.renderSlotCooldowns()
    if not enteredWorld then clearEquipmentProcs(); return end
    local active = {}
    if preview then
        for i, id in ipairs({71644,72416,55637}) do
            local _, _, texture = GetSpellInfo(id)
            active[#active+1] = {key="preview:"..i,slot=i,spellID=id,texture=texture,
                remaining=i==1 and 12 or (i==2 and 0 or 35),large=i==1,ready=i==2}
        end
    else
        for _,source in ipairs(panel.sources) do source.remaining=equipmentOptions.remaining(source) end
        for _, source in ipairs(panel.sources) do
            local groupActive=source.group and source.group.aura and source.group.aura.expires>GetTime()
            if not groupActive then
                local remaining, large, spellID, texture, count, ready
                if source.aura and source.aura.expires > GetTime() then
                    remaining, large, spellID = source.aura.expires-GetTime(), true, source.aura.id
                    texture, count = source.aura.texture, source.aura.count
                else
                    remaining = source.remaining
                    ready = remaining and remaining<=0
                    texture = source.texture
                end
                local neutral = not remaining and source.custom and not source.group
                if neutral and source.members then
                    for _,member in ipairs(source.members) do if member.remaining then neutral=false; break end end
                end
                if (neutral or remaining and (remaining>0 or ready)) and texture then
                    active[#active+1] = {key=source.key,slot=source.slot,spellID=spellID,texture=texture,
                        count=count,remaining=(ready or neutral) and 0 or remaining,neutral=neutral,large=large==true,ready=ready==true}
                end
            end
        end
    end
    local previousOrder=panel.cooldownOrder or {}
    table.sort(active,function(a,b)
        if a.large ~= b.large then return a.large end
        if not a.large and a.remaining~=b.remaining then return a.remaining<b.remaining end
        if a.ready and b.ready then
            local first,second=previousOrder[a.key] or math.huge,previousOrder[b.key] or math.huge
            if first~=second then return first<second end
        end
        local aTrinket, bTrinket = a.slot==13 or a.slot==14, b.slot==13 or b.slot==14
        if aTrinket ~= bTrinket then return aTrinket end
        if a.slot ~= b.slot then return a.slot < b.slot end
        return a.key < b.key
    end)
    if not preview then
        panel.cooldownOrder={}
        local order=0
        for _, data in ipairs(active) do
            if not data.large then order=order+1; panel.cooldownOrder[data.key]=order end
        end
    end
    clearEquipmentProcs()
    for i, data in ipairs(active) do
        local icon = panel.icons[i]
        if not icon then icon = makePlayerProcIcon(panel); panel.icons[i] = icon end
        icon.large, icon.important = data.large,false
        icon.ready = data.ready
        icon.sourceKey, icon.spellID, icon.slot = data.key,data.spellID,data.slot
        icon.image:SetTexture(data.texture)
        icon.timeText:SetText((data.ready or data.neutral) and "" or procTimeText(data.remaining))
        icon.countText:SetText(data.count and data.count>1 and tostring(data.count) or "")
        icon:Show()
    end
    layoutEquipmentProcs()
end

local function refreshEquipmentProcs(rebuild)
    local panel = player.equipmentProcs
    if rebuild then rebuildEquipmentSources() end
    if not equipmentOptions.equipped then equipmentOptions.rememberEquipment() end
    refreshEquipmentUseSpells()
    if not preview then
        for _, source in ipairs(panel.sources) do source.aura=nil end
        for index=1,40 do
            local name, _, texture, count, _, duration, expires, caster, _, _, id = UnitBuff("player",index)
            if not name then break end
            if equipmentOptions.matchNames(id,name) then return refreshEquipmentProcs() end
            local matching = panel.bySpell[id] or panel.byName[name] or panel.useBySpell[id]
            if not matching and caster and UnitIsUnit(caster,"player")
                and isAmount(duration) and duration>0 and isAmount(expires) then
                local named = panel.useByName[name]
                if named and #named==1 then
                    local start, period, enabled = GetInventoryItemCooldown("player",named[1].slot)
                    if enabled==1 and isAmount(start) and isAmount(period) and period>1.5
                        and start+period>GetTime() and math.abs(start-(expires-duration))<=1 then
                        matching=named
                    end
                end
            end
            if matching and #matching==1 and texture and (not caster or UnitIsUnit(caster,"player"))
                and isAmount(duration) and duration>0 and isAmount(expires) and expires>GetTime() then
                local source = matching[1]
                if not source.aura or expires > source.aura.expires then
                    source.aura={id=id,name=name,texture=texture,count=count,expires=expires}
                end
            end
        end
    end
    renderEquipmentProcs()
end

function equipmentOptions.matchNames(id,name)
    local panel=player.equipmentProcs
    local named=panel.byName[name]
    local exact=panel.bySpell[id] or panel.useBySpell[id]
    if not named or not exact or (#named==1 and #exact==1 and named[1]==exact[1]) then return false end
    -- Actual aura/CLEU names are available even if GetSpellInfo is still uncached.
    -- Rebuild once for the newly observed collision, never on a frame timer.
    panel.observedNames=panel.observedNames or {}
    panel.observedNames[id]=name
    rebuildEquipmentSources()
    refreshEquipmentUseSpells()
    return true
end

function equipmentOptions.id(value)
    local id = tonumber(value)
    if id and id > 0 and id < 2147483648 and id == math.floor(id) then return id end
end

function equipmentOptions.normalize()
    local clean = {}
    if type(settings.customEquipment) == "table" then
        for _, record in pairs(settings.customEquipment) do
            if type(record) == "table" then
                local itemID = equipmentOptions.id(record.itemID)
                local enchantID = record.kind == "enchant" and equipmentOptions.id(record.enchantID)
                if itemID and (record.kind == "item" or enchantID) then
                    clean[record.kind..":"..(enchantID or itemID)] = {
                        kind=record.kind,itemID=itemID,enchantID=enchantID,
                        name=type(record.name)=="string" and record.name or tostring(itemID),
                        link=type(record.link)=="string" and record.link or nil,
                        texture=type(record.texture)=="string" and record.texture or nil,
                        auraID=equipmentOptions.id(record.auraID),
                        auraName=not equipmentOptions.id(record.auraID) and type(record.auraName)=="string"
                            and record.auraName~="" and record.auraName or nil}
                end
            end
        end
    end
    settings.customEquipment = clean
end

function equipmentOptions.apply(panel, slots, addSource, bind)
    local function customize(source, record)
        source.custom = true
        source.customRecordKey=record.kind..":"..(record.kind=="enchant" and record.enchantID or record.itemID)
        source.texture = source.texture or record.texture
        if not record.auraID and not record.auraName then return end
        source.explicitAura = true
        source.catalogICDs = source.icds
        source.manualAuraID,source.manualAuraName = record.auraID,record.auraName
        local knownICD = source.icds and source.icds[record.auraID]
        for id, matching in pairs(panel.bySpell) do
            for i=#matching,1,-1 do if matching[i]==source then table.remove(matching,i) end end
            if #matching==0 then panel.bySpell[id]=nil end
        end
        source.icds = nil
        if record.auraID then bind(record.auraID,source,knownICD and {icd=knownICD})
        else
            panel.byName[record.auraName] = panel.byName[record.auraName] or {}
            table.insert(panel.byName[record.auraName],source)
        end
    end
    for slot, gear in pairs(slots) do
        local item = settings.customEquipment["item:"..gear.id]
        if item then customize(gear.source,item) end
        local enchant = settings.customEquipment["enchant:"..gear.enchant]
        if enchant then
            local source = gear.source
            if gear.enchant~=3604 and gear.enchant~=3606 then
                local key = "enchant:"..slot..":"..gear.id..":"..gear.enchant
                source = nil
                for _, candidate in ipairs(panel.sources) do if candidate.key==key then source=candidate; break end end
                source = source or addSource(key,slot,gear.id,false)
            end
            customize(source,enchant)
        end
    end
end

function equipmentOptions.ownedLinks()
    local links = {}
    for slot=1,19 do
        local link = GetInventoryItemLink("player",slot)
        if link then links[#links+1]=link end
    end
    for bag=0,4 do
        for slot=1,GetContainerNumSlots(bag) do
            local link = GetContainerItemLink(bag,slot)
            if link then links[#links+1]=link end
        end
    end
    return links
end

function equipmentOptions.resolve(text, kind)
    text = (text or ""):match("^%s*(.-)%s*$")
    if text=="" then return nil,"Укажи ID, точное имя или ссылку на предмет." end
    local id = equipmentOptions.id(text) or equipmentOptions.id(text:match("item:(%d+)"))
    local links, candidates = equipmentOptions.ownedLinks(), {}
    local function consider(value)
        local name, link = GetItemInfo(value)
        local candidateID = link and equipmentOptions.id(link:match("item:(%d+)"))
        if candidateID and name==text then candidates[candidateID]=link end
    end
    if not id then
        consider(text)
        for _, link in ipairs(links) do consider(link) end
        for _, record in pairs(settings.customEquipment) do consider(record.itemID) end
        for _, data in pairs(equipmentProcData) do
            for _, itemID in ipairs(data.items or {}) do consider(itemID) end
        end
        local link
        for candidateID, candidateLink in pairs(candidates) do
            if id then return nil,"Есть несколько предметов с таким именем. Укажи ID или ссылку." end
            id, link = candidateID,candidateLink
        end
        if not id then return nil,"Предмет не найден в кэше. Укажи ID или выбери вещь из сумки." end
        text = link
    end
    local name, link, _, _, _, _, _, _, location, texture = GetItemInfo(id)
    if not name or not link then
        -- Request metadata, but never save an unverified item ID.
        if not equipmentOptions.query then
            equipmentOptions.query = CreateFrame("GameTooltip", "OwlUIEquipmentQuery", UIParent, "GameTooltipTemplate")
            equipmentOptions.query:SetOwner(UIParent,"ANCHOR_NONE")
        end
        pcall(equipmentOptions.query.SetHyperlink,equipmentOptions.query,"item:"..id)
        equipmentOptions.query:Hide()
        return nil,"Загрузка данных предмета…","loading",id
    end
    if not location or location=="" or location=="INVTYPE_BAG" or location=="INVTYPE_QUIVER" then
        return nil,"Нужен предмет экипировки."
    end
    local enchantID = equipmentOptions.id(text:match("item:%d+:(%d+)"))
    local enchantAmbiguous
    if text:find("item:%d+:%d+") then link=text
    else
        for _, owned in ipairs(links) do
            local ownedID, enchant = owned:match("item:(%d+):(%d+)")
            enchant = equipmentOptions.id(enchant)
            if tonumber(ownedID)==id and enchant then
                if enchantID and enchantID~=enchant then enchantAmbiguous=true end
                enchantID, link = enchant,owned
            end
        end
    end
    if enchantAmbiguous then
        if kind=="enchant" then return nil,"Разные чарки на одинаковых вещах. Выбери нужную ссылкой." end
        enchantID=nil
        local _,baseLink=GetItemInfo(id)
        link=baseLink
    end
    if kind=="enchant" and not enchantID then return nil,"Выбери зачарованную вещь из сумки или экипировки." end
    return {kind=kind or "item",itemID=id,enchantID=enchantID,enchantAmbiguous=enchantAmbiguous,name=name,link=link,texture=texture}
end

function equipmentOptions.classify(record)
    local name,id=GetItemSpell(record.itemID)
    local itemKnown=type(id)=="number" or type(name)=="string" and name~=""
    local enchantKnown,enchantMatch
    for auraID,data in pairs(equipmentProcData) do
        for _,itemID in ipairs(data.items or {}) do if itemID==record.itemID then itemKnown=true; break end end
        if record.enchantID and data.enchant==record.enchantID then
            enchantKnown=true
            if record.auraID==auraID or record.auraName and GetSpellInfo(auraID)==record.auraName then enchantMatch=true end
        end
        if data.gem then
            for socket=1,3 do
                local _,link=GetItemGem(record.link,socket)
                if link and tonumber(link:match("item:(%d+)"))==data.gem then itemKnown=true end
            end
        end
    end
    -- Engineering on-use effects are indexed directly on the native item source.
    if record.enchantID==3604 or record.enchantID==3606 then
        enchantKnown=true
        local auraID=record.enchantID==3604 and 54758 or 54861
        if record.auraID==auraID or record.auraName and GetSpellInfo(auraID)==record.auraName then enchantMatch=true end
    end
    local manual=record.auraID or record.auraName
    if record.enchantAmbiguous and not manual and not itemKnown then
        return nil,"Разные чарки на одинаковых вещах. Выбери нужную ссылкой."
    end
    record.enchantAmbiguous=nil
    if record.kind=="enchant" or enchantMatch or not manual and not itemKnown and enchantKnown then
        record.kind="enchant"
    else record.kind="item"; record.enchantID=nil end
    return manual or record.kind=="item" and itemKnown or record.kind=="enchant" and enchantKnown
end

function equipmentOptions.changed(record)
    if not player then return end
    local key=record.kind..":"..(record.kind=="enchant" and record.enchantID or record.itemID)
    local saving=settings.customEquipment[key]~=nil
    if not saving then
        for timerKey,saved in pairs(settings.gearCooldowns) do
            if type(saved)=="table" and saved.recordKey==key then settings.gearCooldowns[timerKey]=nil end
        end
    end
    local function sameEffect(source)
        if not saving then return false end
        if source.cooldownCause=="equip" then return true end
        if not record.auraID and not record.auraName then return not source.explicitAura end
        if record.auraID then
            return source.manualAuraID==record.auraID or source.icds and source.icds[record.auraID]
                or source.aura and source.aura.id==record.auraID
        end
        if source.manualAuraName==record.auraName or source.aura and source.aura.name==record.auraName then return true end
        for id in pairs(source.icds or {}) do
            local observed=player.equipmentProcs.observedNames
            if GetSpellInfo(id)==record.auraName or observed and observed[id]==record.auraName then return true end
        end
    end
    for _, source in ipairs(player.equipmentProcs.sources) do
        local link = GetInventoryItemLink("player",source.slot)
        local enchant = link and tonumber(link:match("item:%d+:(%d+)"))
        local owns = source.customRecordKey==key
        if not source.customRecordKey then
            if record.kind=="item" then
                owns = source.native and source.itemID==record.itemID
            elseif enchant==record.enchantID then
                owns = source.key=="enchant:"..source.slot..":"..source.itemID..":"..enchant
                    or source.native and (enchant==3604 or enchant==3606)
            end
        end
        if owns then
            if not sameEffect(source) then settings.gearCooldowns[source.key] = nil end
        end
    end
    refreshEquipmentProcs(true)
end

function equipmentOptions.make()
    local config = style.equipmentUI
    local options = CreateFrame("Frame", "OwlUIEquipmentOptions", UIParent)
    options.name, options.parent = "Настройка тринек/чарок/вещей","Owl UI"
    options:Hide()
    local scroll = CreateFrame("ScrollFrame","OwlUIEquipmentScrollFrame",options,"UIPanelScrollFrameTemplate")
    scroll:SetPoint("TOPLEFT",options,"TOPLEFT",0,-4)
    scroll:SetPoint("BOTTOMRIGHT",options,"BOTTOMRIGHT",-24,4)
    local content = CreateFrame("Frame",nil,scroll)
    content:SetWidth(config.width)
    content:SetHeight(config.listY+40+config.rows*config.rowHeight)
    scroll:SetScrollChild(content)
    local function label(parent,text,size,x,y,width)
        local control = makeLabel(parent,size)
        control:SetPoint("TOPLEFT",parent,"TOPLEFT",x,y)
        if width then control:SetWidth(width) end
        control:SetJustifyH("LEFT"); control:SetText(text)
        return control
    end
    local function button(parent,text,width,x,y)
        local control = CreateFrame("Button",nil,parent,"UIPanelButtonTemplate")
        control:SetWidth(width); control:SetHeight(config.controlHeight)
        control:SetPoint("TOPLEFT",parent,"TOPLEFT",x,y)
        control:SetText(text); control:GetFontString():SetFont(style.media.healthFont,12,"OUTLINE")
        return control
    end
    local function input(name,caption,y)
        label(content,caption,12,config.inset,-y,config.inputWidth)
        local control = CreateFrame("EditBox",name,content,"InputBoxTemplate")
        control:SetPoint("TOPLEFT",content,"TOPLEFT",config.inset+4,-y-32)
        control:SetWidth(config.inputWidth); control:SetHeight(config.controlHeight)
        control:SetFont(style.media.healthFont,12,"OUTLINE")
        control:SetAutoFocus(false); control:SetMaxLetters(300); control:SetText("")
        control:SetScript("OnEscapePressed",function(self) self:ClearFocus() end)
        return control
    end
    label(content,"Owl UI",20,config.inset,-config.inset)
    label(content,options.name,16,config.inset,-48,config.width-2*config.inset)
    label(content,"После добавления предметов аддон будет отображать их проки слева от игрока. Для некоторых предметов нужно будет добавить название бафа который они дают.",12,config.inset,-76,config.width-2*config.inset)
    options.page, options.rows = 1,{}
    options.itemInput = input("OwlUIEquipmentItemInput","Предмет: ID, точное имя или через shift из сумки",config.itemY)
    options.auraInput = input("OwlUIEquipmentAuraInput","Бафф: ID, точное имя (пусто - попробовать определить автоматически)",config.auraY)
    options.addButton = button(content,"Добавить",130,config.inset,-config.submitY)
    options.status = label(content,"",12,config.inset,-config.statusY,config.width-2*config.inset)
    local loading=CreateFrame("Frame",nil,content)
    options.loading=loading
    loading:SetPoint("TOPLEFT",options.itemInput,"BOTTOMLEFT",0,-8)
    loading:SetWidth(config.inputWidth); loading:SetHeight(config.loadingHeight)
    local track=loading:CreateTexture(nil,"BACKGROUND")
    track:SetAllPoints(loading); track:SetTexture(style.media.white); track:SetVertexColor(unpack(style.colors.track))
    loading.segment=loading:CreateTexture(nil,"ARTWORK")
    loading.segment:SetTexture(style.media.white); loading.segment:SetVertexColor(unpack(style.colors.cast))
    loading.segment:SetWidth(config.loadingSegment); loading.segment:SetHeight(config.loadingHeight)
    loading.segment:SetPoint("LEFT",loading,"LEFT",0,0)
    label(loading,"Загрузка данных предмета…",12,0,-config.loadingHeight-6,config.inputWidth)
    loading:Hide()
    label(content,"Добавленные вещи и чарки",14,config.inset,-config.listY+24)
    for i=1,config.rows do
        local row = CreateFrame("Frame",nil,content)
        row:SetPoint("TOPLEFT",content,"TOPLEFT",config.inset,-config.listY-(i-1)*config.rowHeight)
        row:SetWidth(config.width-2*config.inset); row:SetHeight(config.rowHeight)
        row.icon = row:CreateTexture(nil,"ARTWORK")
        row.icon:SetPoint("TOPLEFT",row,"TOPLEFT",0,-4)
        row.icon:SetWidth(config.iconSize); row.icon:SetHeight(config.iconSize)
        row.info = label(row,"",12,config.iconSize+8,-2,config.width-2*config.inset-config.iconSize-8)
        row.info:SetHeight(50)
        row.editButton = button(row,"Изменить",90,config.width-2*config.inset-190,-56)
        row.deleteButton = button(row,"Удалить",90,config.width-2*config.inset-90,-56)
        row:Hide(); options.rows[i]=row
    end
    local bottom = -config.listY-config.rows*config.rowHeight-4
    options.previousButton = button(content,"Назад",90,config.inset,bottom)
    options.nextButton = button(content,"Далее",90,config.inset+102,bottom)
    options.pageText = label(content,"",12,config.inset+208,bottom-5,config.width-config.inset-208)
    local editing,pending
    local function cancelLoading(message)
        pending=nil
        loading:Hide()
        options.addButton:Enable()
        if message then options.status:SetText(message) end
    end
    options:SetScript("OnHide",function() cancelLoading() end)
    options.itemInput:SetScript("OnTextChanged",function() cancelLoading("") end)
    options.auraInput:SetScript("OnTextChanged",function() cancelLoading("") end)
    local function refresh()
        local keys = {}
        for key in pairs(settings.customEquipment) do keys[#keys+1]=key end
        table.sort(keys)
        local pages = math.max(1,math.ceil(#keys/config.rows))
        options.page=math.min(options.page,pages)
        for index,row in ipairs(options.rows) do
            local key = keys[(options.page-1)*config.rows+index]
            local record = key and settings.customEquipment[key]
            row.key = key
            if record then
                local equipped
                for slot=1,19 do
                    local link=GetInventoryItemLink("player",slot)
                    local id,enchant
                    if link then id,enchant=link:match("item:(%d+):(%d+)") end
                    if (record.kind=="item" and tonumber(id)==record.itemID)
                        or (record.kind=="enchant" and tonumber(enchant)==record.enchantID) then equipped=true; break end
                end
                local effect = record.auraName or (record.auraID and ((GetSpellInfo(record.auraID) or "Эффект").." ("..record.auraID..")")) or "автоматически"
                row.icon:SetTexture(record.texture or style.media.white)
                local idText = record.kind=="enchant" and "Чарка "..record.enchantID or "ID "..record.itemID
                row.info:SetText(record.name.." — "..idText.."\n"..effect.."; "..(equipped and "надето" or "не надето"))
                row:Show()
            else row:Hide() end
        end
        options.pageText:SetText(#keys==0 and "Пока ничего не добавлено" or options.page.." / "..pages)
    end
    options.refresh = refresh
    options:SetScript("OnShow",refresh)
    options.previousButton:SetScript("OnClick",function() options.page=math.max(1,options.page-1); refresh() end)
    options.nextButton:SetScript("OnClick",function() options.page=options.page+1; refresh() end)
    local function submit(request)
        if InCombatLockdown() then options.status:SetText("Измени настройки вне боя."); return end
        local record,message,state,id=equipmentOptions.resolve(request.item,request.kind)
        if not record then
            if state=="loading" then
                pending=request; pending.id=id; pending.started=pending.started or GetTime(); pending.elapsed=0
                options.status:SetText("")
                loading:Show(); options.addButton:Disable()
            else options.status:SetText(message) end
            return
        end
        local aura = request.aura:match("^%s*(.-)%s*$")
        if aura~="" then
            record.auraID=equipmentOptions.id(aura) or equipmentOptions.id(aura:match("spell:(%d+)"))
            if not record.auraID then
                if tonumber(aura) then options.status:SetText("Некорректный ID эффекта."); return end
                record.auraName=aura
            end
        end
        local known,effectMessage=equipmentOptions.classify(record)
        if not known then
            options.status:SetText(effectMessage or "Не удалось определить эффект предмета или чарки. Укажи ID или точное имя бафа, который они дают.")
            options.auraInput:SetFocus()
            return
        end
        local key=record.kind..":"..(record.enchantID or record.itemID)
        if editing and editing~=key then
            local previous=settings.customEquipment[editing]
            settings.customEquipment[editing]=nil
            if previous then equipmentOptions.changed(previous) end
        end
        settings.customEquipment[key]=record
        editing=nil; options.addButton:SetText("Добавить")
        equipmentOptions.changed(record); refresh()
        options.status:SetText("Сохранено. На панели отображаются только надетые вещи.")
    end
    options.addButton:SetScript("OnClick",function()
        if pending then return end
        local previous=editing and settings.customEquipment[editing]
        submit({item=options.itemInput:GetText(),aura=options.auraInput:GetText(),kind=previous and previous.kind})
    end)
    loading:SetScript("OnUpdate",function(_,elapsed)
        if not pending then cancelLoading(); return end
        if InCombatLockdown() then cancelLoading("Измени настройки вне боя."); return end
        if options.itemInput:GetText()~=pending.item or options.auraInput:GetText()~=pending.aura then cancelLoading(); return end
        local age=GetTime()-pending.started
        if age>=8 then cancelLoading("Не удалось загрузить данные предмета. Повтори добавление."); return end
        local phase=(age*.8)%2
        if phase>1 then phase=2-phase end
        loading.segment:ClearAllPoints()
        loading.segment:SetPoint("LEFT",loading,"LEFT",phase*(config.inputWidth-config.loadingSegment),0)
        pending.elapsed=pending.elapsed+elapsed
        if pending.elapsed<.25 then return end
        pending.elapsed=0
        if GetItemInfo(pending.id) then
            local request=pending
            cancelLoading()
            submit(request)
        end
    end)
    for _,row in ipairs(options.rows) do
        row.editButton:SetScript("OnClick",function()
            local record=settings.customEquipment[row.key]
            if not record then return end
            cancelLoading()
            editing=row.key
            options.itemInput:SetText(record.kind=="enchant"
                and (record.link or "item:"..record.itemID..":"..record.enchantID) or tostring(record.itemID))
            options.auraInput:SetText(record.auraName or (record.auraID and tostring(record.auraID)) or "")
            options.addButton:SetText("Применить")
        end)
        row.deleteButton:SetScript("OnClick",function()
            if InCombatLockdown() then options.status:SetText("Измени настройки вне боя."); return end
            local record=settings.customEquipment[row.key]
            if not record then return end
            cancelLoading()
            settings.customEquipment[row.key]=nil
            editing=nil; options.addButton:SetText("Добавить")
            equipmentOptions.changed(record); refresh()
            options.status:SetText("Удалено. Встроенные соответствия восстановлены.")
        end)
    end
    local function accept(link)
        if type(link)~="string" or not link:find("item:%d+") then return false end
        options.itemInput:SetText(link)
        return true
    end
    local function receive()
        local kind,id,link=GetCursorInfo()
        if kind=="item" and accept(link or (id and "item:"..id)) then ClearCursor() end
    end
    options.itemInput:SetScript("OnReceiveDrag",receive)
    hooksecurefunc("HandleModifiedItemClick",function(link)
        if IsModifiedClick("CHATLINK") and not ChatEdit_GetActiveWindow()
            and options:IsVisible() and options.itemInput:HasFocus() then accept(link) end
    end)
    options:RegisterEvent("PLAYER_EQUIPMENT_CHANGED"); options:RegisterEvent("UNIT_INVENTORY_CHANGED")
    options:RegisterEvent("PLAYER_REGEN_DISABLED"); options:RegisterEvent("PLAYER_LEAVING_WORLD")
    options:SetScript("OnEvent",function(_,event)
        if event=="PLAYER_REGEN_DISABLED" or event=="PLAYER_LEAVING_WORLD" then cancelLoading()
        elseif options:IsVisible() then refresh() end
    end)
    InterfaceOptions_AddCategory(options)
end

function equipmentOptions.procDuration(source,id)
    if source.ambiguous then return end
    local duration=source.icds and source.icds[id]
    if not duration and source.catalogICDs then
        duration=source.catalogICDs[id]
        if not duration then
            -- A renamed server buff can still belong to an item with one known ICD.
            for _,known in pairs(source.catalogICDs) do
                if duration and duration~=known then duration=nil; break end
                duration=known
            end
        end
    end
    if not duration and source.native and source.useKnown then return end
    if not duration and source.explicitAura and equipmentProcData[id] then duration=equipmentProcData[id].icd end
    if not duration and source.custom and not (source.native and source.useKnown) then duration=45 end
    return duration
end

function equipmentOptions.startCooldown(source,duration,cause)
    source.cooldownEnd,source.cooldownDuration=GetTime()+duration,duration
    source.cooldownKnown,source.cooldownCause=true,cause
    settings.gearCooldowns[source.key]={expires=time()+duration,duration=duration,cause=cause,recordKey=source.customRecordKey}
end

function equipmentOptions.rememberEquipment()
    equipmentOptions.equipped={}
    for slot=1,19 do equipmentOptions.equipped[slot]=GetInventoryItemLink("player",slot) end
end

function equipmentOptions.onEquip(slot)
    if not equipmentOptions.equipped then equipmentOptions.rememberEquipment(); return end
    local link=GetInventoryItemLink("player",slot)
    local previous=equipmentOptions.equipped[slot]
    equipmentOptions.equipped[slot]=link
    if not link or link==previous then return end
    for _,source in ipairs(player.equipmentProcs.sources) do
        if source.slot==slot and not source.ambiguous and not source.group and not source.key:match("^set:") then
            local _,_,enabled=GetInventoryItemCooldown("player",slot)
            if not (source.native and (source.useKnown or enabled==1)) then
                local duration=equipmentOptions.procDuration(source,source.manualAuraID)
                if not duration and not source.explicitAura then
                    for _,known in pairs(source.icds or {}) do duration=math.max(duration or 0,known) end
                end
                if duration and duration>0 and (not source.cooldownEnd or source.cooldownEnd<GetTime()+duration) then
                    equipmentOptions.startCooldown(source,duration,"equip")
                end
            end
        end
    end
    renderEquipmentProcs()
end

-- Keep the standard character-slot cooldowns in sync without replacing any
-- global cooldown API. Native item use cooldowns keep their longer remaining time.
equipmentOptions.slotNames={
    "CharacterHeadSlot","CharacterNeckSlot","CharacterShoulderSlot","CharacterShirtSlot",
    "CharacterChestSlot","CharacterWaistSlot","CharacterLegsSlot","CharacterFeetSlot",
    "CharacterWristSlot","CharacterHandsSlot","CharacterFinger0Slot","CharacterFinger1Slot",
    "CharacterTrinket0Slot","CharacterTrinket1Slot","CharacterBackSlot","CharacterMainHandSlot",
    "CharacterSecondaryHandSlot","CharacterRangedSlot","CharacterTabardSlot",
}
equipmentOptions.slotTimers={}
function equipmentOptions.renderSlotCooldowns(forceSlot)
    if not player then return end
    local best={}
    if enteredWorld then
        for _,source in ipairs(player.equipmentProcs.sources) do
            if source.cooldownEnd and source.cooldownEnd>GetTime() and not source.ambiguous then
                local current=best[source.slot]
                if not current or source.cooldownEnd>current.cooldownEnd then best[source.slot]=source end
            end
        end
    end
    for slot,name in ipairs(equipmentOptions.slotNames) do
        local widget=_G[name.."Cooldown"]
        local source,previous=best[slot],equipmentOptions.slotTimers[slot]
        if widget and (source or previous) then
            local start,duration,enabled=GetInventoryItemCooldown("player",slot)
            if enabled~=1 or not isAmount(start) or not isAmount(duration) or duration<=1.5 then start,duration=0,0 end
            if source and source.cooldownEnd>start+duration then
                source.cooldownDuration=source.cooldownDuration or source.cooldownEnd-GetTime()
                duration=source.cooldownDuration
                start=source.cooldownEnd-duration
            end
            if forceSlot==true or forceSlot==slot or not previous or previous.start~=start or previous.duration~=duration then
                widget:SetCooldown(start,duration)
                if duration>0 then widget:Show() else widget:Hide() end
            end
            equipmentOptions.slotTimers[slot]=source and {start=start,duration=duration} or nil
        end
    end
end

function equipmentOptions.installSlotHooks()
    if type(PaperDollItemSlotButton_Update)=="function" then
        hooksecurefunc("PaperDollItemSlotButton_Update",function(button) equipmentOptions.renderSlotCooldowns(button:GetID()) end)
    end
    if CharacterFrame then CharacterFrame:HookScript("OnShow",function() equipmentOptions.renderSlotCooldowns(true) end) end
end

local function equipmentProcLog(_, event, sourceGUID, _, _, destGUID, _, _, spellID, spellName, _, auraType)
    if event ~= "SPELL_AURA_APPLIED"
        and event ~= "SPELL_DAMAGE" and event ~= "SPELL_HEAL" and event ~= "SPELL_ENERGIZE" then return end
    local guid = UnitGUID("player")
    if not guid then return end
    if sourceGUID~=guid then
        if (sourceGUID~=nil and sourceGUID~="") or destGUID~=guid or event~="SPELL_AURA_APPLIED" or auraType~="BUFF" then return end
    end
    equipmentOptions.matchNames(spellID,spellName)
    local matching = player.equipmentProcs.bySpell[spellID] or player.equipmentProcs.byName[spellName]
    if not matching or #matching~=1 then return end
    local source = matching[1]
    local duration = equipmentOptions.procDuration(source,spellID)
    if duration and (source.cooldownCause=="equip" or not source.cooldownEnd or GetTime()>=source.cooldownEnd) then
        equipmentOptions.startCooldown(source,duration,"proc")
    end
    refreshEquipmentProcs()
end

local function updateCombatFeedback(button)
    local unit = button.unit
    if not UnitExists(unit) or unitStatus(unit) then
        renderCombatFeedback(button)
    elseif unit == "target" then
        -- The target's combat flag also covers fights with other players/groups.
        renderCombatFeedback(button, UnitAffectingCombat(unit))
    else
        renderCombatFeedback(button, UnitAffectingCombat(unit), UnitThreatSituation(unit))
    end
end

-- Target aura policy is independent of the player's proc/equipment filter.
-- Raid IDs: installed DBM-Icecrown; defensive states: TMW DontMelee equivalencies.
local targetLongAuraDuration = 60
local importantTargetBuffs = {
    [8599]=true, [26662]=true, [28747]=true, [72143]=true, [72737]=true,
    [69166]=true, [71912]=true, [70842]=true,
    [50334]=true, [5277]=true, [26669]=true, [871]=true, [20230]=true,
    [47585]=true, [6940]=true, [1022]=true, [5599]=true, [10278]=true,
    [642]=true, [498]=true, [45438]=true, [48792]=true, [34471]=true, [19574]=true,
}
for _, definitions in pairs(classProcAuras) do
    for _, entry in ipairs(definitions) do
        for _, id in ipairs(entry.ids) do importantTargetBuffs[id]=true end
    end
end
-- Explicit raid states may be returned as harmful; never substitute player auras.
local targetRaidStates = {[69127]=true}
local sharedTargetDebuffs = {
    [770]=true, [16857]=true, -- Faerie Fire / Feral
    [22959]=true, [12579]=true, [17800]=true, -- Improved Scorch / Winter's Chill / Shadow Mastery
    [1130]=true, [14323]=true, [14324]=true, [14325]=true, [53338]=true, -- Hunter's Mark ranks
    [33196]=true, [33197]=true, [33198]=true, -- Misery ranks
}

-- Actual target aura IDs, not learned talent IDs. Sources: TrinityCore 3.3.5
-- spell scripts, AzerothCore spell_ranks, and DrDamage's debuff equivalencies.
-- This controls order and reduced size; it never permits foreign procs/DoTs through the filter.
local secondaryTargetDebuffs = {
    [60431]=true, [60432]=true, [60433]=true, -- Earth and Moon
    [58179]=true, [58180]=true, [58181]=true, -- Infected Wounds
    [12721]=true, -- Deep Wounds periodic damage (not talent ranks)
    [30069]=true, [30070]=true, [46856]=true, [46857]=true, -- Blood Frenzy / Trauma
    [12654]=true, [22959]=true, [12579]=true, -- Ignite / Improved Scorch / Winter's Chill
    [33196]=true, [33197]=true, [33198]=true, [48301]=true, -- Misery / Mind Trauma
    [17800]=true, [32391]=true, -- Shadow Mastery / verified max-rank Shadow Embrace
    [50508]=true, [50509]=true, [50510]=true, -- Crypt Fever
    [51726]=true, [51734]=true, [51735]=true, -- Ebon Plague
    [63468]=true, -- Piercing Shots
    [61840]=true, [21183]=true, [54498]=true, [54499]=true, -- Righteous Vengeance / Heart of the Crusader
    [68055]=true, [67]=true, [26017]=true, -- Judgements of the Just / Vindication
    [58684]=true, [58683]=true, -- Savage Combat; Deadly Poison stays primary
    [63685]=true, -- Frozen Power root; Flame Shock / Stormstrike stay primary
}

local function clearTargetAuraRow(row)
    for _, icon in ipairs(row.icons) do
        icon:Hide(); icon.timeText:SetText(""); icon.countText:SetText("")
        icon.spellID, icon.expires, icon.previewRemaining = nil,nil,nil
        for _, patch in ipairs(icon.glow) do patch:Hide() end
    end
    row:Hide()
end

local function clearTargetAuras(reset)
    if not target or not target.buffs then return end
    for _, row in ipairs({target.buffs,target.debuffs}) do
        clearTargetAuraRow(row)
        if reset then row.cache, row.serial = {},0 end
    end
    if reset then target.auraGUID=nil end
end

local function makeTargetAuraRows()
    local function row()
        local panel = CreateFrame("Frame",nil,target)
        panel:SetWidth(target:GetWidth()); panel:SetHeight(style.playerProcs.importantSize)
        panel.icons, panel.cache, panel.serial = {},{},0
        for i=1,3 do panel.icons[i]=makePlayerProcIcon(panel); panel.icons[i]:Hide() end
        panel:Hide()
        return panel
    end
    target.buffs, target.debuffs = row(),row()
    target.buffs:SetPoint("BOTTOMLEFT",target,"TOPLEFT",0,style.targetAuras.buffOffset)
    target.debuffs:SetPoint("BOTTOMLEFT",player.procs,"BOTTOMLEFT",panelOffset,0)
end

local function layoutTargetAuraRow(row)
    local config, usedWidth, count = style.playerProcs,0,0
    for _, icon in ipairs(row.icons) do
        if icon:IsShown() then
            local size = (icon.own==false or icon.secondary) and config.normalSize or config.importantSize
            icon:SetWidth(size); icon:SetHeight(size)
            usedWidth = usedWidth + (count>0 and config.gap or 0) + size
            count = count+1
        end
    end
    local x = row==target.buffs and math.max(0,target:GetWidth()-usedWidth) or 0
    row:SetWidth(target:GetWidth())
    for _, icon in ipairs(row.icons) do
        if icon:IsShown() then
            icon:ClearAllPoints()
            icon:SetPoint("BOTTOMLEFT",row,"BOTTOMLEFT",x,0)
            x = x+icon:GetWidth()+config.gap
        end
    end
    if count>0 then row:Show() else row:Hide() end
end

local function renderTargetAuraRow(row, active)
    clearTargetAuraRow(row)
    table.sort(active,function(a,b)
        if a.own ~= b.own then return a.own end
        if a.secondary ~= b.secondary then return not a.secondary end
        if a.long ~= b.long then return not a.long end
        return a.order < b.order
    end)
    for i, aura in ipairs(active) do
        local icon = row.icons[i]
        if not icon then icon=makePlayerProcIcon(row); row.icons[i]=icon end
        for _, patch in ipairs(icon.glow) do patch:Hide() end
        icon.spellID, icon.own, icon.expires = aura.id,aura.own,aura.expires
        icon.secondary = row==target.debuffs and aura.secondary or false
        icon.previewRemaining = aura.remaining
        icon.image:SetTexture(aura.texture)
        icon.countText:SetText(aura.count>1 and tostring(aura.count) or "")
        local remaining = preview and aura.remaining or (aura.expires and aura.expires-GetTime())
        icon.timeText:SetText(remaining and procTimeText(remaining) or "")
        icon:Show()
    end
    layoutTargetAuraRow(row)
end

local function refreshTargetAuras()
    if not enteredWorld then clearTargetAuras(true); return end
    if preview then
        local function sample(id, own, order, seconds, count)
            local _,_,texture=GetSpellInfo(id)
            return {id=id,own=own,order=order,long=not seconds or seconds>=targetLongAuraDuration,
                secondary=secondaryTargetDebuffs[id] == true,
                remaining=seconds,texture=texture,count=count or 0}
        end
        renderTargetAuraRow(target.buffs,{sample(26662,true,1,12),sample(72143,true,2,8),sample(69127,true,3)})
        renderTargetAuraRow(target.debuffs,{sample(48463,true,1,11,2),sample(60433,true,2,12),sample(22959,false,3,14)})
        return
    end
    local guid = UnitGUID("target")
    if not UnitExists("target") or not guid or unitStatus("target") then clearTargetAuras(true); return end
    if target.auraGUID ~= guid then clearTargetAuras(true); target.auraGUID=guid end
    local buffs, debuffs, buffCache, debuffCache = {},{},{},{}
    local function add(row, active, cache, id, name, texture, count, duration, expires, caster, own)
        if not texture then return end
        duration, expires = duration or 0,expires or 0
        if not isAmount(duration) or not isAmount(expires) then return end
        if duration>0 then
            if expires<=GetTime() then return end
        elseif expires~=0 then return end
        local source = own and "player" or (caster and (UnitGUID(caster) or caster) or "unknown")
        local key = tostring(id or name)..":"..source
        if cache[key] then return end
        local previous = row.cache[key]
        if not previous then row.serial=row.serial+1 end
        local aura = {id=id,texture=texture,count=isAmount(count) and count or 0,
            own=own,order=previous and previous.order or row.serial,
            secondary=row==target.debuffs and secondaryTargetDebuffs[id] == true or false,
            long=duration==0 or duration>=targetLongAuraDuration}
        if duration>0 then aura.expires=expires end
        cache[key], active[#active+1] = aura,aura
    end
    for index=1,40 do
        local name,_,texture,count,kind,duration,expires,caster,_,_,id=UnitBuff("target",index)
        if not name then break end
        if importantTargetBuffs[id] or targetRaidStates[id] or kind=="Enrage" then
            add(target.buffs,buffs,buffCache,id,name,texture,count,duration,expires,caster,true)
        end
    end
    for index=1,40 do
        local name,_,texture,count,_,duration,expires,caster,_,_,id=UnitDebuff("target",index)
        if not name then break end
        if targetRaidStates[id] then
            add(target.buffs,buffs,buffCache,id,name,texture,count,duration,expires,caster,true)
        else
            local own = caster and UnitIsUnit(caster,"player") and true or false
            if own or sharedTargetDebuffs[id] then
                add(target.debuffs,debuffs,debuffCache,id,name,texture,count,duration,expires,caster,own)
            end
        end
    end
    -- A target swap during the snapshot must never commit old auras to a new GUID.
    if UnitGUID("target") ~= guid then clearTargetAuras(true); return end
    target.buffs.cache, target.debuffs.cache = buffCache,debuffCache
    renderTargetAuraRow(target.buffs,buffs)
    renderTargetAuraRow(target.debuffs,debuffs)
end

local function updateTargetAuraTimers()
    if not target or not target.buffs then return end
    if not enteredWorld then return end
    if not preview and (UnitGUID("target")~=target.auraGUID or not UnitExists("target")) then
        refreshTargetAuras(); return
    end
    for _, row in ipairs({target.buffs,target.debuffs}) do
        local expired = false
        for _, icon in ipairs(row.icons) do
            if icon:IsShown() then
                local remaining = preview and icon.previewRemaining or (icon.expires and icon.expires-GetTime())
                if remaining and remaining<=0 then
                    icon:Hide(); icon.timeText:SetText(""); icon.countText:SetText("")
                    icon.spellID, icon.expires = nil,nil
                    expired=true
                else
                    icon.timeText:SetText(remaining and procTimeText(remaining) or "")
                end
            end
        end
        if expired then layoutTargetAuraRow(row) end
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
    updateCombatFeedback(button)
    if not healthEvent then updateIdentity(button) end
    updateResource(button)
    if button == target then
        updateThreat()
        if not UnitExists("target") or unitStatus("target") then clearTargetAuras(true) end
    end
    if not healthEvent or not UnitExists(button.unit) then
        updateRaidMark(button)
        if button == player then
            updatePlayerIcons()
            updatePvp()
        end
    end
end

local function refreshPanels(restoreCheck, restoreCast)
    if restoreCheck and not readyCheckActive and not readyCheckExpires then
        readyCheckRecovery = "world"
    end
    updateReadyCheck(restoreCheck)
    refreshPlayerProcs()
    refreshEquipmentProcs(true)
    refreshTargetAuras()
    if preview then
        previewPlayerCast()
        targetCast.preview()
        renderHealth(player, 24350, 30000, style.colors.class.DRUID)
        renderHealth(target, 186400, 186400 / 0.73, style.colors.reaction.hostile)
        renderResource(player, 4500, 6000, "MANA")
        renderSwing(2.3, 1.15)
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
        renderCombatFeedback(target, true)
        renderCombatFeedback(pet, true, 3)
        renderRaidMark(player, 1)
        renderRaidMark(target, 7)
        renderPvp("Alliance")
        renderReadyCheck(player, "ready")
        renderReadyCheck(target)
        renderPlayerIcons({leader = true, loot = true, damage = true, combat = true})
    else
        if restoreCast or restoreCheck then
            restorePlayerCast()
            targetCast.restore()
        else
            updatePlayerCast()
            targetCast.update()
        end
        updateSwing()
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
    local restoreCast = firstSetup or enteringWorld or preview ~= settings.configMode
    if firstSetup then
        player = makePanel("player", PlayerFrame)
        target = makePanel("target", TargetFrame)
        local function updateTargetIndicators()
            if enteredWorld and not preview then
                updateRaidMark(target)
                updateReadyCheck()
                if target.buffs then refreshTargetAuras() end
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
        player.actionBars = makePlayerActionBars()
        player.swing = makeSwingBar()
        player.castBar = makeCastBar(UIParent, player.resource:GetWidth())
        -- Retain the old icon center so the attached proc/aura panels stay put.
        player.castBar:SetPoint("RIGHT", player.swing, "TOPRIGHT", 0, 30)
        player.procs = makePlayerProcPanel()
        player.equipmentProcs = makeEquipmentProcPanel()
        makeTargetAuraRows()
        target.castBar = makeCastBar(target, target:GetWidth())
        target.castBar:SetPoint("BOTTOMRIGHT", target.debuffs, "TOPRIGHT", 0, 19)
        player:HookScript("OnHide", function() if not preview then clearSwing(true) end end)
        makePlayerIndicators(player)
        UIParent:HookScript("OnSizeChanged", onLayoutChanged)
    end
    layoutPanels()
    refreshNameMetrics()

    if preview ~= settings.configMode then
        clearPlayerCast(true)
        targetCast.clear(true)
        clearSwing()
        swordProc, slamStart = nil, nil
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
    refreshPanels(firstSetup or enteringWorld, restoreCast)
    if firstSetup then
        configureNativePanels()
        suppressNativePlayerCast()
        player.bottomInterface = configureBottomInterface()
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
    "UNIT_AURA",
    "PLAYER_EQUIPMENT_CHANGED", "UNIT_INVENTORY_CHANGED",
    "COMBAT_LOG_EVENT_UNFILTERED", "UNIT_ATTACK", "UNIT_SPELLCAST_SUCCEEDED",
    "UNIT_SPELLCAST_START", "UNIT_SPELLCAST_INTERRUPTED",
    "UNIT_SPELLCAST_SENT", "UNIT_SPELLCAST_STOP", "UNIT_SPELLCAST_FAILED", "UNIT_SPELLCAST_DELAYED",
    "UNIT_SPELLCAST_CHANNEL_START", "UNIT_SPELLCAST_CHANNEL_UPDATE", "UNIT_SPELLCAST_CHANNEL_STOP",
    "UNIT_SPELLCAST_CHANNEL_INTERRUPTED", "UNIT_ENTERED_VEHICLE",
    "PLAYER_ENTER_COMBAT", "PLAYER_LEAVE_COMBAT", "START_AUTOREPEAT_SPELL", "STOP_AUTOREPEAT_SPELL",
}) do
    driver:RegisterEvent(event)
end
driver:SetScript("OnUpdate", function(self, elapsed)
    updateTargetAuraTimers()
    if enteredWorld and player then updatePlayerProcTimers() end
    if enteredWorld and player then
        local panel = player.equipmentProcs
        panel.elapsed = (panel.elapsed or 0) + elapsed
        if panel.elapsed >= 0.1 then panel.elapsed=0; renderEquipmentProcs() end
    end
    if enteredWorld and player then updatePlayerCast(); targetCast.update() end
    if enteredWorld and player and not preview then updateSwing() end
    if readyCheckExpires and GetTime() >= readyCheckExpires then clearReadyCheck() end
    -- Refresh aggregate threat even without a selected enemy or a pet combat event.
    if enteredWorld and player and not preview then
        unitStatusElapsed = unitStatusElapsed + elapsed
        if unitStatusElapsed >= 0.2 then
            unitStatusElapsed = 0
            if player:IsVisible() then updateCombatFeedback(player) end
            if target:IsVisible() then updateCombatFeedback(target) end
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
driver:SetScript("OnEvent", function(self, event, unit, ...)
    if event == "ADDON_LOADED" then
        if unit == "OwlUnitFrames" then
            if type(OwlUnitFramesDB) ~= "table" then
                OwlUnitFramesDB = {}
            end
            settings = OwlUnitFramesDB
            settings.gearCooldowns = type(settings.gearCooldowns)=="table" and settings.gearCooldowns or {}
            equipmentOptions.normalize()
            settings.configMode = settings.configMode == true
            settings.iconTextureSample = nil -- Remove the retired texture experiment preference.
            makeBindingOptions()
            equipmentOptions.make()
            equipmentOptions.installSlotHooks()
            self:UnregisterEvent("ADDON_LOADED")
        end
    elseif not settings then
        return
    elseif event == "PLAYER_ENTERING_WORLD" then
        enteredWorld = true
        applySettings(true)
        equipmentOptions.rememberEquipment()
        if not player then
            showStatus()
        elseif InCombatLockdown() then
            refreshPanels(true)
        end
    elseif event == "PLAYER_LEAVING_WORLD" then
        enteredWorld = false
        if player then clearPlayerProcs() end
        if player then clearEquipmentProcs() end
        equipmentOptions.renderSlotCooldowns()
        clearTargetAuras(true)
        if player then clearSwing(true) end
        if player then clearPlayerCast(true) end
        targetCast.clear(true)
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
            renderCombatFeedback(target)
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
        if event == "UNIT_AURA" then
            if not preview then
                if unit == "player" then refreshPlayerProcs(); refreshEquipmentProcs() end
                if unit and (unit=="target" or UnitIsUnit(unit,"target")) then refreshTargetAuras() end
            end
            return
        elseif event == "PLAYER_EQUIPMENT_CHANGED" or (event == "UNIT_INVENTORY_CHANGED" and unit=="player") then
            refreshEquipmentProcs(true)
            if event=="PLAYER_EQUIPMENT_CHANGED" then equipmentOptions.onEquip(unit) end
            return
        elseif event == "PLAYER_DEAD" or event == "PLAYER_ALIVE" or event == "PLAYER_UNGHOST" then
            if not preview then refreshPlayerProcs() end
        end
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
        -- Keep Quartz's attack mode current even while only the display is in preview.
        if event == "PLAYER_ENTER_COMBAT" then
            local _, class = UnitClass("player")
            local _, _, offhandLow, offhandHigh = UnitDamage("player")
            if class == "DRUID" or (isAmount(offhandLow) and isAmount(offhandHigh)
                and math.abs(offhandLow - offhandHigh) <= 0.1) then swingMode = "melee" end
            return
        elseif event == "START_AUTOREPEAT_SPELL" then
            swingMode = "ranged"
            return
        elseif event == "PLAYER_LEAVE_COMBAT" or event == "STOP_AUTOREPEAT_SPELL" then
            local stopped = event == "PLAYER_LEAVE_COMBAT" and "melee" or "ranged"
            if swingMode == stopped then swingMode = nil end
            return
        end
        if preview then return end

        targetCast.event(event, unit, ...)
        if playerCastEvent(event, unit, ...) then return end

        if event == "COMBAT_LOG_EVENT_UNFILTERED" then
            equipmentProcLog(unit, ...)
            playerCastLog(unit, ...)
            targetCast.log(unit, ...)
            swingCombatLog(unit, ...)
            return
        elseif event == "UNIT_SPELLCAST_SUCCEEDED" then
            if unit == "player" then
                local spell = ...
                swingCast(event, spell)
                -- Start at launch: RANGE_DAMAGE arrives after projectile travel.
                if spell and spell == GetSpellInfo(75) then
                    startSwing("ranged")
                elseif spell then
                    for _, id in ipairs(swingResetSpellIDs) do
                        if spell == GetSpellInfo(id) then startSwing("melee"); break end
                    end
                end
            end
            return
        elseif event == "UNIT_SPELLCAST_START" or event == "UNIT_SPELLCAST_INTERRUPTED" then
            if unit == "player" then
                local spell = ...
                swingCast(event, spell)
            end
            return
        elseif event == "UNIT_ATTACK" then
            if unit == "player" then updateSwingSpeed() end
            return
        elseif event == "PLAYER_TARGET_CHANGED" then
            threatElapsed = 0
            targetOfTargetElapsed = 0
            refreshTargetAuras()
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
            if unit and (unit == "target" or UnitIsUnit(unit, "target")) then
                if event == "UNIT_FLAGS" then updatePanel(target) end
                updateCombatFeedback(target)
            end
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
        updateSwing()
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
