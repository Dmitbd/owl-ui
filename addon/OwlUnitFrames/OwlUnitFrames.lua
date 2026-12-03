-- Keep development in this TOC-listed file so changes work with /reload.
OwlUnitFrames = {
    version = "0.1.0",
    style = OwlStyle,
}

local style = OwlUnitFrames.style
local panelOffset = 300
local threatFontSize = 18
local gaugeSize = 28
local gaugeTextOffset = gaugeSize + 4
local targetResourceHeight = 10
local settings
local enteredWorld
local player, target, targetOfTarget, pet
local preview
local layoutHeight
local nameMetricsDirty = true
local threatElapsed = 0
local targetOfTargetElapsed = 0

local function makeLabel(owner, fontSize)
    local label = owner:CreateFontString(nil, "OVERLAY")
    label:SetFont(style.media.healthFont, fontSize or 14, "OUTLINE")
    label:SetTextColor(1, 1, 1)
    return label
end

local iconSlots = {
    leader = {"TOPLEFT", 6, 39}, assistant = {"TOPLEFT", 6, 39}, loot = {"TOPLEFT", 26, 39},
    maintank = {"TOPLEFT", 46, 39}, mainassist = {"TOPLEFT", 66, 39},
    tank = {"BOTTOMLEFT", 1, 9}, healer = {"BOTTOMLEFT", 1, 9}, damage = {"BOTTOMLEFT", 1, 9},
    combat = {"BOTTOM", -9, 9}, rest = {"BOTTOM", -9, 9},
    afk = {"BOTTOM", -9, 9}, dnd = {"BOTTOM", -9, 9},
}
local statusIconOrder = {"combat", "rest", "afk", "dnd"}

local function makePlayerIcons(button)
    local icons = {}
    for key, slot in pairs(iconSlots) do
        local icon = CreateFrame("Frame", nil, button.health)
        icon:SetWidth(18)
        icon:SetHeight(18)
        icon:SetPoint("TOPLEFT", button, unpack(slot))
        local texCoords = style.iconTexCoords[key]

        local shadow = icon:CreateTexture(nil, "BACKGROUND")
        shadow:SetTexture(style.media.unitFrameIcons)
        shadow:SetTexCoord(unpack(texCoords))
        shadow:SetVertexColor(unpack(style.colors.track))
        shadow:SetPoint("TOPLEFT", icon, "TOPLEFT", 0, -1)
        shadow:SetWidth(18)
        shadow:SetHeight(18)

        local foreground = icon:CreateTexture(nil, "ARTWORK")
        foreground:SetTexture(style.media.unitFrameIcons)
        foreground:SetTexCoord(unpack(texCoords))
        foreground:SetVertexColor(unpack(style.colors.selection))
        foreground:SetAllPoints(icon)
        icon:Hide()
        icons[key] = icon
    end
    return icons
end

local function makeBarArtwork(owner, layer, coordinates)
    local textures = {}
    local u, v = coordinates.u, coordinates.v
    for row = 1, 3 do
        for column = 1, 3 do
            local texture = owner:CreateTexture(nil, layer)
            texture:SetTexture(style.media.unitFrameBar)
            texture:SetTexCoord(u[column], u[column + 1], v[row], v[row + 1])
            textures[#textures + 1] = texture
        end
    end
    return textures
end

local function tintBarArtwork(textures, color)
    for _, texture in ipairs(textures) do
        texture:SetVertexColor(unpack(color))
    end
end

-- Stretch the middle patches, keeping the corners sized independently of the fill.
local function layoutBarArtwork(textures, owner, x, y, width, height, corner)
    if textures.width == width then return end
    textures.width = width
    local cap = math.min(corner, width / 2)
    local widths = {cap, width - 2 * cap, cap}
    local heights = {corner, height - 2 * corner, corner}
    for row = 1, 3 do
        local columnX = x
        for column = 1, 3 do
            local texture = textures[(row - 1) * 3 + column]
            local patchWidth = widths[column]
            if patchWidth > 0 then
                texture:ClearAllPoints()
                texture:SetPoint("TOPLEFT", owner, "TOPLEFT", columnX, y)
                texture:SetWidth(patchWidth)
                texture:SetHeight(heights[row])
                texture:Show()
            else
                texture:Hide()
            end
            columnX = columnX + patchWidth
        end
        y = y - heights[row]
    end
end

local function makeTargetResourceBar(button)
    local bar = CreateFrame("Frame", nil, button)
    bar:SetFrameLevel(button.health:GetFrameLevel() + 1)
    bar:SetHeight(targetResourceHeight)
    bar:SetPoint("TOP", button, "BOTTOM", 0, targetResourceHeight / 2)
    local rounded = style.unitFrameBarTexCoords.rounded
    bar.track = makeBarArtwork(bar, "BORDER", rounded)
    bar.fill = makeBarArtwork(bar, "ARTWORK", rounded)
    tintBarArtwork(bar.track, style.colors.track)
    bar.amount = makeLabel(bar, 20)
    bar.amount:SetPoint("BOTTOM", bar, "BOTTOM", 0, 0)
    bar:Hide()
    return bar
end

local function makeGaugeTexture(gauge, layer, y)
    local texture = gauge:CreateTexture(nil, layer)
    texture:SetTexture(style.media.unitFrameIcons)
    texture:SetWidth(gaugeSize)
    texture:SetHeight(gaugeSize)
    texture:SetPoint("LEFT", gauge, "LEFT", 0, y)
    return texture
end

local function layoutThreatGauge(gauge)
    gauge:SetWidth(gaugeTextOffset + gauge.reserve:GetStringWidth())
end

local function makeThreatGauge(button)
    local gauge = CreateFrame("Frame", nil, button)
    gauge:SetHeight(gaugeSize)
    gauge:SetPoint("TOP", button, "BOTTOM", 0, -16)
    gauge.faceShadow = makeGaugeTexture(gauge, "BACKGROUND", -1)
    gauge.needleShadow = makeGaugeTexture(gauge, "BACKGROUND", -1)
    gauge.faceShadow:SetVertexColor(unpack(style.colors.track))
    gauge.needleShadow:SetVertexColor(unpack(style.colors.track))
    gauge.face = makeGaugeTexture(gauge, "BORDER", 0)
    gauge.needle = makeGaugeTexture(gauge, "ARTWORK", 0)
    local faceCoords = style.iconTexCoords.threatGauge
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
    button.level:SetPoint(side, button, "BOTTOM" .. side, isTarget and inset or 22, 0)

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

local function makeStatusBar(owner)
    local track = owner:CreateTexture(nil, "BACKGROUND")
    track:SetAllPoints(owner)
    track:SetTexture(style.media.white)
    track:SetVertexColor(unpack(style.colors.track))

    local fill = CreateFrame("StatusBar", nil, owner)
    fill:SetPoint("TOPLEFT", owner, "TOPLEFT", 1, -1)
    fill:SetPoint("BOTTOMRIGHT", owner, "BOTTOMRIGHT", -1, 1)
    fill:SetStatusBarTexture(style.media.white)
    fill:SetMinMaxValues(0, 1)
    return fill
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
    local labelOwner = health
    if isTarget then
        button.resource = makeTargetResourceBar(button)
        button.threat = makeThreatGauge(button)
        labelOwner = CreateFrame("Frame", nil, button)
        labelOwner:SetAllPoints(button)
        labelOwner:SetFrameLevel(button.resource:GetFrameLevel() + 1)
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

    local markOwner = button.health
    if mirrored then
        button.raidMarkLayer = CreateFrame("Frame", nil, button)
        button.raidMarkLayer:SetAllPoints(button)
        markOwner = button.raidMarkLayer
    end
    local mark = markOwner:CreateTexture(nil, "OVERLAY")
    mark:SetTexture("Interface\\TargetingFrame\\UI-RaidTargetingIcons")
    mark:SetWidth(18)
    mark:SetHeight(18)
    mark:SetPoint("CENTER", button, "BOTTOM", 0, 0)
    mark:Hide()
    button.raidMark = mark
    return button
end

local function makePetPanel()
    local button = makeCompactPanel("pet", player, PetFrame, true)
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
    -- Draw the marker above both status bars, including the resource's child fill.
    button.raidMarkLayer:SetFrameLevel(bar.fill:GetFrameLevel() + 1)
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
    health:SetValue(fraction or 0)
    health:SetStatusBarColor(unpack(color or style.colors.track))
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
    layoutBarArtwork(bar.track, bar, 0, 0, barWidth, targetResourceHeight, 2)
    layoutBarArtwork(bar.fill, bar, 1, -1, (barWidth - 2) * bar.fraction, targetResourceHeight - 2, 1)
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
            layoutBarArtwork(bar.fill, bar, 1, -1, 0, targetResourceHeight - 2, 1)
        else
            bar.fill:SetValue(0)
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
        bar.fill:SetStatusBarColor(unpack(color))
        bar.fill:SetValue(fraction)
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

local function renderPet(name, current, maximum, color, raidIndex)
    renderTargetName(pet, name, false)
    renderHealthFill(pet.health, current, maximum, color)
    pet.amount:SetText(color and style.FormatNumber(current) or "")
    renderRaidMark(pet, raidIndex)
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
        renderPet(UnitName(unit), current, maximum, color, GetRaidTargetIndex(unit))
    end
    updateResource(pet)
end

local needleU0, needleU1, needleV0, needleV1 = unpack(style.iconTexCoords.threatNeedle)
local needleU = (needleU0 + needleU1) / 2
local needleV = (needleV0 + needleV1) / 2
-- The central square can rotate through any angle without sampling the next cell.
local needleHalf = (needleU1 - needleU0) / (2 * math.sqrt(2))

local function setNeedleTexCoords(gauge, ...)
    gauge.needle:SetTexCoord(...)
    gauge.needleShadow:SetTexCoord(...)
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
    end
    gauge.text:SetText(math.floor(percent + 0.5) .. "%")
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
    if not healthEvent then updateIdentity(button) end
    updateResource(button)
    if button == target then
        updateThreat()
    elseif not healthEvent then
        updatePlayerIcons()
    end
end

local function refreshPanels()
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
        renderPet("Ворон", 8400, 12000, style.colors.reaction.friendly, 4)
        renderResource(pet, 72, 100, "FOCUS")
        renderPlayerIcons({leader = true, loot = true, damage = true, combat = true})
    else
        updateLiveUnit(player)
        updateLiveUnit(target)
        updateTargetOfTarget()
        updatePet()
    end
end

local function applySettings()
    if not enteredWorld or InCombatLockdown() then
        return
    end
    local firstSetup = not player
    if firstSetup then
        player = makePanel("player", PlayerFrame)
        target = makePanel("target", TargetFrame)
        targetOfTarget = makeCompactPanel("targettarget", target)
        targetOfTarget:SetScript("OnShow", function()
            if not preview then updateTargetOfTarget() end
        end)
        pet = makePetPanel()
        pet:SetScript("OnShow", function()
            if not preview then updatePet() end
        end)
        pet:HookScript("OnHide", function(self)
            if not preview and not UnitExists(self.unit) then updatePet() end
        end)
        player.resource = makePlayerResourceBar()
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
    refreshPanels()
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
    UNIT_HEALTH = true, UNIT_MAXHEALTH = true, UNIT_NAME_UPDATE = true, UNIT_FACTION = true,
    PLAYER_FLAGS_CHANGED = true, PLAYER_DEAD = true, PLAYER_ALIVE = true, PLAYER_UNGHOST = true,
}
local driver = CreateFrame("Frame")
for event in pairs(powerEvents) do
    driver:RegisterEvent(event)
end
for _, event in ipairs({
    "ADDON_LOADED", "PLAYER_ENTERING_WORLD", "PLAYER_REGEN_ENABLED", "PLAYER_TARGET_CHANGED",
    "UNIT_TARGET", "RAID_TARGET_UPDATE", "UNIT_PET", "PET_UI_UPDATE",
    "UNIT_HEALTH", "UNIT_MAXHEALTH", "UNIT_FACTION", "PLAYER_FLAGS_CHANGED",
    "PLAYER_DEAD", "PLAYER_ALIVE", "PLAYER_UNGHOST", "PARTY_MEMBERS_CHANGED",
    "RAID_ROSTER_UPDATE", "CVAR_UPDATE", "DISPLAY_SIZE_CHANGED", "UNIT_NAME_UPDATE", "UNIT_LEVEL", "PLAYER_LEVEL_UP",
    "UNIT_THREAT_SITUATION_UPDATE", "UNIT_THREAT_LIST_UPDATE", "PLAYER_REGEN_DISABLED",
    "PLAYER_UPDATE_RESTING", "PARTY_LEADER_CHANGED", "PARTY_LOOT_METHOD_CHANGED", "PLAYER_ROLES_ASSIGNED",
}) do
    driver:RegisterEvent(event)
end
driver:SetScript("OnUpdate", function(self, elapsed)
    if not target or preview or not target:IsVisible() then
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
            self:UnregisterEvent("ADDON_LOADED")
        end
    elseif not settings then
        return
    elseif event == "PLAYER_ENTERING_WORLD" then
        enteredWorld = true
        applySettings()
        if not player then
            showStatus()
        elseif InCombatLockdown() then
            refreshPanels()
        end
    elseif event == "PLAYER_REGEN_ENABLED" then
        local pending = not player or preview ~= settings.configMode
        applySettings()
        if pending and player and preview == settings.configMode then
            showStatus()
        end
    elseif player and (event == "CVAR_UPDATE" or event == "DISPLAY_SIZE_CHANGED") then
        onLayoutChanged()
    elseif player and not preview then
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
            updateTargetOfTarget()
            renderRaidMark(pet, GetRaidTargetIndex("pet"))
        elseif event == "UNIT_PET" or event == "PET_UI_UPDATE" then
            if event == "PET_UI_UPDATE" or unit == "player" then updatePet() end
        elseif powerEvents[event] then
            if unit == "player" then updateResource(player) end
            if unit == "target" then updateResource(target) end
            if unit and (unit == "pet" or UnitIsUnit(unit, "pet")) then updateResource(pet) end
        elseif event == "UNIT_THREAT_SITUATION_UPDATE" or event == "UNIT_THREAT_LIST_UPDATE" then
            if not unit or unit == "player" or unit == "target" or UnitIsUnit(unit, "target") then
                updateThreat()
            end
        elseif event == "PLAYER_LEVEL_UP" then
            updateIdentity(player)
            updateIdentity(target)
            layoutTargetResource()
        else
            local healthEvent = event == "UNIT_HEALTH" or event == "UNIT_MAXHEALTH"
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
