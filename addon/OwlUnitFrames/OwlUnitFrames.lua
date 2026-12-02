-- Keep development in this TOC-listed file so changes work with /reload.
OwlUnitFrames = {
    version = "0.1.0",
    style = OwlStyle,
}

local style = OwlUnitFrames.style
local threatFontSize = 18
local threatTextOffset = -4
local threatHeight = 10
local settings
local enteredWorld
local player, target
local preview
local layoutHeight
local nameMetricsDirty = true
local threatElapsed = 0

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

local function makeThreatBar(button)
    local threat = CreateFrame("Frame", nil, button)
    threat:SetFrameLevel(button.health:GetFrameLevel() + 1)
    threat:SetHeight(threatHeight)
    local coordinates = style.unitFrameBarTexCoords
    threat.glow = makeBarArtwork(threat, "BACKGROUND", coordinates.glow)
    threat.track = makeBarArtwork(threat, "BORDER", coordinates.rounded)
    threat.fill = makeBarArtwork(threat, "ARTWORK", coordinates.rounded)
    tintBarArtwork(threat.track, style.colors.track)
    threat:Hide()
    return threat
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

local function makePanel(unit, nativeButton)
    local button = CreateFrame("Button", nil, UIParent, "SecureUnitButtonTemplate")
    button:SetWidth(280)
    button:SetHeight(30)
    button.unit = unit

    local track = button:CreateTexture(nil, "BACKGROUND")
    track:SetAllPoints(button)
    track:SetTexture(style.media.white)
    track:SetVertexColor(unpack(style.colors.track))

    local health = CreateFrame("StatusBar", nil, button)
    health:SetPoint("TOPLEFT", button, "TOPLEFT", 1, -1)
    health:SetPoint("BOTTOMRIGHT", button, "BOTTOMRIGHT", -1, 1)
    health:SetStatusBarTexture(style.media.white)
    health:SetMinMaxValues(0, 1)
    button.health = health
    local isTarget = unit == "target"
    local labelOwner = health
    if isTarget then
        local threat = makeThreatBar(button)
        labelOwner = CreateFrame("Frame", nil, button)
        labelOwner:SetAllPoints(button)
        labelOwner:SetFrameLevel(threat:GetFrameLevel() + 1)
        threat.text = makeLabel(labelOwner, threatFontSize)
        threat.text:SetPoint("LEFT", threat, "LEFT", threatTextOffset, 0)
        threat.text:Hide()
        threat.reserve = makeLabel(labelOwner, threatFontSize)
        threat.reserve:SetText("100%")
        threat.reserve:Hide()
        threat.fontSize = threatFontSize
        button.threat = threat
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

    SecureUnitButton_OnLoad(button, unit)
    -- Let the stock secure button open its menu, including protected focus actions.
    button:SetAttribute("*type2", "click")
    button:SetAttribute("*clickbutton2", nativeButton)
    button:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    button:SetScript("OnEnter", UnitFrame_OnEnter)
    button:SetScript("OnLeave", UnitFrame_OnLeave)
    button:SetScript("OnHide", function(self)
        if GameTooltip:IsOwned(self) then
            GameTooltip:Hide()
        end
    end)

    return button
end

local function configureNativePanels()
    local hiddenParent = CreateFrame("Frame", nil, UIParent)
    hiddenParent:SetAllPoints(UIParent)
    hiddenParent:Hide()

    -- In Wrath the stock pet inherits visibility from PlayerFrame. Keep its anchors.
    if PetFrame and PetFrame:GetParent() == PlayerFrame then
        local anchors = {}
        for i = 1, PetFrame:GetNumPoints() do
            local point, frame, relativePoint, x, y = PetFrame:GetPoint(i)
            anchors[i] = {point, frame or PlayerFrame, relativePoint, x, y}
        end
        PetFrame:SetParent(UIParent)
        PetFrame:ClearAllPoints()
        for _, anchor in ipairs(anchors) do
            PetFrame:SetPoint(unpack(anchor))
        end
    end

    -- Blizzard swaps PlayerFrame and PetFrame units for vehicles, even in combat.
    -- Its own Show/Hide calls must still work inside the vehicle-only parent.
    local vehicleParent = CreateFrame("Frame", nil, UIParent)
    vehicleParent:SetAllPoints(UIParent)
    RegisterStateDriver(vehicleParent, "visibility", "[vehicleui] show; hide")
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
    player:SetPoint("CENTER", UIParent, "BOTTOM", -300, y)
    target:ClearAllPoints()
    target:SetPoint("CENTER", UIParent, "BOTTOM", 300, y)
end

local function renderHealth(button, current, maximum, color, status)
    local fraction = current and maximum and maximum > 0 and math.min(current / maximum, 1)
    button.health:SetValue(fraction or 0)
    button.health:SetStatusBarColor(unpack(color or style.colors.track))
    local amountText, percentText = "", ""
    if color then
        local maximumText = style.FormatNumber(maximum and maximum > 0 and maximum or nil)
        amountText = style.FormatNumber(current) .. " / " .. maximumText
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

local function updatePanel(button)
    local unit = button.unit
    if not UnitExists(unit) then
        renderHealth(button)
    elseif not UnitIsConnected(unit) then
        renderHealth(button, nil, nil, nil, "Не в сети")
    elseif UnitIsGhost(unit) then
        renderHealth(button, nil, nil, nil, "Призрак")
    elseif UnitIsDead(unit) then
        renderHealth(button, nil, nil, nil, "Мёртв")
    else
        renderHealth(button, UnitHealth(unit), UnitHealthMax(unit), healthColor(unit))
    end
end

local function renderTargetName(name, isPlayer, metricsChanged)
    if not metricsChanged and name == target.lastName and isPlayer == target.lastNameWasPlayer then
        return
    end
    target.lastName, target.lastNameWasPlayer = name, isPlayer
    target.ellipsis:Hide()
    if not name or name == "" then
        target.name:SetText("")
        return
    end

    local size = 14
    local measure = target.nameMeasure
    measure:SetFont(style.media.healthFont, size, "OUTLINE")
    measure:SetText(name)
    local limit = target.nameLimit
    if isPlayer then
        while size > 1 and measure:GetStringWidth() > limit do
            size = size - 1
            measure:SetFont(style.media.healthFont, size, "OUTLINE")
        end
    elseif measure:GetStringWidth() > limit then
        local boundary = #name + 1
        repeat
            boundary = boundary - 1
            -- Move to the first byte of the code point being removed.
            while boundary > 1 do
                local byte = name:byte(boundary)
                if byte < 128 or byte >= 192 then break end
                boundary = boundary - 1
            end
            measure:SetText(name:sub(1, boundary - 1))
        until boundary == 1 or measure:GetStringWidth() <= limit
        name = name:sub(1, boundary - 1)
        target.ellipsis:Show()
    end
    target.name:SetFont(style.media.healthFont, size, "OUTLINE")
    target.name:SetText(name)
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
    renderTargetName(target.lastName, target.lastNameWasPlayer, true)
end

local function layoutThreatBar()
    local bar = target.threat
    if not bar.fraction then return end

    local targetWidth = target:GetWidth()
    local _, _, _, amountInset = target.amount:GetPoint()
    local _, _, _, levelOffset = target.level:GetPoint()
    local left = math.max(targetWidth * 0.5 + 14,
        amountInset + target.amount:GetStringWidth() + 6 - threatTextOffset)
    local right = targetWidth + levelOffset - target.level:GetStringWidth() - 14
    local barWidth = right - left
    -- The fill needs room between the one-unit borders.
    if barWidth <= 2 then
        bar.text:Hide()
        bar:Hide()
        return
    end

    bar:ClearAllPoints()
    bar:SetPoint("TOPLEFT", target, "BOTTOMLEFT", left, threatHeight / 2)
    bar:SetWidth(barWidth)
    layoutBarArtwork(bar.track, bar, 0, 0, barWidth, threatHeight, 2)
    layoutBarArtwork(bar.fill, bar, 1, -1, (barWidth - 2) * bar.fraction, threatHeight - 2, 1)
    layoutBarArtwork(bar.glow, bar, -6, 6, bar.glowing and barWidth + 12 or 0, threatHeight + 12, 8)

    local textSpace = barWidth - threatTextOffset - 1
    local reserve = bar.reserve
    local size = threatFontSize
    if bar.fontSize ~= size then reserve:SetFont(style.media.healthFont, size, "OUTLINE") end
    local width = reserve:GetStringWidth()
    while width > textSpace and size > 1 do
        size = size - 1
        reserve:SetFont(style.media.healthFont, size, "OUTLINE")
        width = reserve:GetStringWidth()
    end
    if bar.fontSize ~= size then
        bar.text:SetFont(style.media.healthFont, size, "OUTLINE")
        bar.fontSize = size
    end
    if width <= textSpace then bar.text:Show() else bar.text:Hide() end
    bar:Show()
end

local function onLayoutChanged()
    nameMetricsDirty = true
    layoutPanels()
    refreshNameMetrics()
    layoutThreatBar()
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
        if button == target then renderTargetName(nil, nil) else button.name:SetText("") end
        renderLevel(button.level)
        return
    end
    local name = UnitName(unit)
    local level = UnitLevel(unit) or -1
    if button == target then
        renderTargetName(name, UnitIsPlayer(unit))
        renderLevel(button.level, level > 0 and level or "??", targetLevelColor(level))
    else
        button.name:SetText(name or "")
        renderLevel(button.level, level > 0 and level or nil)
    end
end

local function renderThreat(status, scaledPercent)
    local bar = target.threat
    local color = style.colors.threat[status]
    if not color or type(scaledPercent) ~= "number" or scaledPercent ~= scaledPercent
        or scaledPercent < 0 or scaledPercent == math.huge then
        bar.fraction = nil
        bar.glowing = false
        bar.text:SetText("")
        bar.text:Hide()
        bar:Hide()
        return
    end
    local percent = math.min(scaledPercent, 100)
    bar.fraction = percent / 100
    bar.glowing = status > 0 and percent > 0
    if bar.color ~= color then
        bar.color = color
        tintBarArtwork(bar.fill, color)
        tintBarArtwork(bar.glow, color)
    end
    bar.text:SetText(math.floor(percent + 0.5) .. "%")
    layoutThreatBar()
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
        player.name:SetText("Сова")
        renderLevel(player.level, 80)
        renderTargetName("Древний хранитель Забытых Пещер", false)
        renderLevel(target.level, 83, style.colors.difficulty.verydifficult)
        renderThreat(0, 67)
        renderPlayerIcons({leader = true, loot = true, damage = true, combat = true})
    else
        updateLiveUnit(player)
        updateLiveUnit(target)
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
        UIParent:HookScript("OnSizeChanged", onLayoutChanged)
    end
    layoutPanels()
    refreshNameMetrics()

    if preview ~= settings.configMode then
        preview = settings.configMode
        threatElapsed = 0
        player:EnableMouse(not preview)
        target:EnableMouse(not preview)
        if preview then
            if GameTooltip:IsOwned(player) or GameTooltip:IsOwned(target) then
                GameTooltip:Hide()
            end
            UnregisterUnitWatch(target)
            target:Show()
        else
            -- The secure driver updates target visibility even during combat.
            RegisterUnitWatch(target)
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

local driver = CreateFrame("Frame")
for _, event in ipairs({
    "ADDON_LOADED", "PLAYER_ENTERING_WORLD", "PLAYER_REGEN_ENABLED", "PLAYER_TARGET_CHANGED",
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
        return
    end
    threatElapsed = threatElapsed + elapsed
    if threatElapsed >= 0.5 then
        threatElapsed = 0
        updateThreat()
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
            updateLiveUnit(target)
        elseif event == "UNIT_THREAT_SITUATION_UPDATE" or event == "UNIT_THREAT_LIST_UPDATE" then
            if not unit or unit == "player" or unit == "target" or UnitIsUnit(unit, "target") then
                updateThreat()
            end
        elseif event == "PLAYER_LEVEL_UP" then
            updateIdentity(player)
            updateIdentity(target)
            layoutThreatBar()
        else
            local healthEvent = event == "UNIT_HEALTH" or event == "UNIT_MAXHEALTH"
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
