local STYLE = assert(OwlStyle, "OwlNameplates requires OwlStyle")
local BAR_HEIGHT = 8
local BAR_WIDTH_SCALE = 0.81
local NAME_OFFSET_Y = 9
local HEALTH_FONT_SIZE = 10
local HEALTH_FONT = STYLE.media.healthFont
local UPDATE_INTERVAL = 0.1
local DEBUFF_SIZE = 20
local DEBUFF_GAP = 3
local DEBUFF_OFFSET_Y = 7
local DEBUFF_FONT_SIZE = 12
local CAST_HEIGHT = 14
local CAST_OFFSET_Y = 7
local CAST_ICON_SIZE = 16
local CAST_FONT_SIZE = 11
local CAST_COLOR = STYLE.colors.cast
local REACTION_COLORS = STYLE.colors.reaction
local CLASS_COLORS = STYLE.colors.class
local TRACK_COLOR = STYLE.colors.track
local BORDER_SIZE = STYLE.barShape.border
local HOVER_OPACITY = 0.30
local TARGET_ARROW_GAP = 6
local TARGET_ARROW_SIZE = 18
local AGGRO_COLOR = STYLE.colors.aggro
local BORDER_TEXTURE = STYLE.media.border
local DEFAULT_HEALTH_TEXTURE = STYLE.media.statusBar
local plates = {}
local pendingPlates = {}
local knownReactions = {}
local ownDebuffs = {}
local activeCasts = {}
local stoppedCasts = {}
local observedCastTimes = {}
local identityPending = {}
local updateFrame = 0
local auraSerial = 0
local auraDirty = true
local playerGUID = UnitGUID("player")
local childCount

local function SetPlateTextFont(text, size)
    if not text:SetFont(HEALTH_FONT, size, "OUTLINE") then
        text:SetFont(STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF", size, "OUTLINE")
    end
end

local function HideDebuffIcons(state)
    for _, icon in ipairs(state.bar and state.bar.debuffIcons or {}) do icon:Hide() end
end

local function ClearPendingIdentity(plate)
    for unit, candidate in pairs(identityPending) do
        if candidate.plate == plate then identityPending[unit] = nil end
    end
end

local function HideCastBar(state)
    local bar = state.bar and state.bar.castBar
    if bar then bar:Hide() end
end

local function RestoreNativeCast(state)
    if not state.castSuppressed then return end
    state.castSuppressed = nil
    state.nativeCast:SetAlpha(state.castAlpha)
    state.castAlpha = nil
    for region, original in pairs(state.castArt or {}) do
        region:SetTexCoord(unpack(original.coords))
        region:SetAlpha(original.alpha)
    end
    state.castArt = nil
end

local function SuppressNativeCast(state)
    if not state.nativeCast then return end
    if not state.castSuppressed then state.castAlpha = state.nativeCast:GetAlpha() end
    state.castSuppressed = true
    if not state.castHooked then
        hooksecurefunc(state.nativeCast, "SetAlpha", function(frame, alpha)
            if state.castSuppressed and alpha ~= 0 then frame:SetAlpha(0) end
        end)
        state.nativeCast:HookScript("OnShow", function()
            state.castStopped = nil
            if state.castSuppressed then SuppressNativeCast(state) end
        end)
        state.castHooked = true
    end
    -- This is a sibling of the HP, not the parent of the replacement.
    -- Keep IsShown and numeric values available for the native fallback.
    state.nativeCast:SetAlpha(0)
    state.castArt = state.castArt or {}
    state.castArtHooked = state.castArtHooked or {}
    for _, region in ipairs(state.castRegions or {}) do
        if not state.castArt[region] then
            state.castArt[region] = {alpha = region:GetAlpha(), coords = {region:GetTexCoord()}}
        end
        if not state.castArtHooked[region] then
            hooksecurefunc(region, "Show", function(art)
                if state.castSuppressed then art:SetAlpha(0); art:SetTexCoord(0, 0, 0, 0) end
            end)
            hooksecurefunc(region, "SetAlpha", function(art, alpha)
                if state.castSuppressed and alpha ~= 0 then art:SetAlpha(0) end
            end)
            hooksecurefunc(region, "SetTexCoord", function(art, a, b, c, d)
                if state.castSuppressed and (a ~= 0 or b ~= 0 or c ~= 0 or d ~= 0) then art:SetTexCoord(0, 0, 0, 0) end
            end)
            state.castArtHooked[region] = true
        end
        region:SetAlpha(0)
        region:SetTexCoord(0, 0, 0, 0)
    end
end

local function FindHealthTextures(...)
    local border, highlight, threat, level
    local classificationIcons = {}
    for index = 1, select("#", ...) do
        local region = select(index, ...)
        if region and region:GetObjectType() == "Texture" then
            local texture = region:GetTexture()
            if type(texture) == "string" and texture:lower() == BORDER_TEXTURE then
                if region:GetBlendMode() == "ADD" then
                    highlight = highlight or region
                else
                    border = border or region
                end
            elseif type(texture) == "string" then
                local path = texture:lower():gsub("/", "\\"):gsub("%.blp$", ""):gsub("%.tga$", "")
                if path:find("nameplate%-glow") or path:find("ui%-targetingframe%-flash") then
                    threat = threat or region
                elseif path == "interface\\tooltips\\elitenameplateicon"
                    or path == "interface\\tooltips\\rareelitenameplateicon"
                    or path == "interface\\targetingframe\\ui-targetingframe-skull" then
                    classificationIcons[#classificationIcons + 1] = region
                end
            end
        elseif region and region:GetObjectType() == "FontString" then
            local text = region:GetText()
            if text == "??" or tonumber(text) then level = level or region end
        end
    end
    return border, highlight, threat, level, classificationIcons
end

local function CheckOrderedHighlight(highlight, name, level)
    if highlight and highlight:GetObjectType() == "Texture" and name and name:GetObjectType() == "FontString"
        and level and level:GetObjectType() == "FontString" then
        return highlight
    end
end

local function FindOrderedHighlight(plate, health)
    local _, _, _, _, _, highlight, name, level = plate:GetRegions()
    local _, _, healthHighlight, healthName, healthLevel = health:GetRegions()
    return CheckOrderedHighlight(highlight, name, level) or CheckOrderedHighlight(healthHighlight, healthName, healthLevel)
end

local function FindOrderedLevel(plate, health)
    local _, _, _, _, _, highlight, name, level = plate:GetRegions()
    if CheckOrderedHighlight(highlight, name, level) then return level end
    local _, _, healthHighlight, healthName, healthLevel = health:GetRegions()
    if CheckOrderedHighlight(healthHighlight, healthName, healthLevel) then return healthLevel end
end

local function FindCastRegions(plate)
    local _, _, border, shield, icon, highlight, name, level = plate:GetRegions()
    local regions = {}
    if CheckOrderedHighlight(highlight, name, level) then
        for _, region in pairs({border, shield, icon}) do
            if region and region:GetObjectType() == "Texture" then regions[#regions + 1] = region end
        end
        return regions, icon, shield
    end
    return regions
end

local function FindPlateName(name, ...)
    for index = 1, select("#", ...) do
        local region = select(index, ...)
        if region and region:GetObjectType() == "FontString" then
            local text = region:GetText()
            if (name and text == name) or (not name and text and text ~= "" and text ~= "??" and not tonumber(text)) then
                return region
            end
        end
    end
end

local function FindAttackableTargetPlate()
    if not UnitCanAttack("player", "target") then return end
    local name = UnitName("target")
    if not name then return end

    local match, matchName
    for plate, state in pairs(plates) do
        if plate:IsShown() and state.health:IsShown() and plate:GetAlpha() >= 0.99 then
            local nameRegion = FindPlateName(name, plate:GetRegions()) or FindPlateName(name, state.health:GetRegions())
            if nameRegion then
                if match then return end
                state.name = nameRegion
                match, matchName = plate, nameRegion
            end
        end
    end
    return match, matchName
end

local function SetArtworkShown(artwork, shown)
    for _, texture in ipairs(artwork or {}) do
        if shown and texture.barVisible then texture:Show() else texture:Hide() end
    end
end

local function CreateRoundedBarArtwork(bar, aggro)
    -- Create the glow first so the permanent dark border covers its interior.
    if aggro then
        bar.aggroArtwork = STYLE.CreateBarArtwork(bar, "BACKGROUND", "glow")
        STYLE.TintBarArtwork(bar.aggroArtwork, AGGRO_COLOR[1], AGGRO_COLOR[2], AGGRO_COLOR[3], 0.65)
        SetArtworkShown(bar.aggroArtwork, false)
        bar.aggroOutline = STYLE.CreateBarArtwork(bar, "BACKGROUND")
        STYLE.TintBarArtwork(bar.aggroOutline, AGGRO_COLOR[1], AGGRO_COLOR[2], AGGRO_COLOR[3], 0.95)
        SetArtworkShown(bar.aggroOutline, false)
    end
    bar.borderArtwork = STYLE.CreateBarArtwork(bar, "BACKGROUND")
    bar.trackArtwork = STYLE.CreateBarArtwork(bar, "BORDER")
    bar.fillArtwork = STYLE.CreateBarArtwork(bar, "ARTWORK")
    STYLE.TintBarArtwork(bar.borderArtwork, unpack(TRACK_COLOR))
    STYLE.TintBarArtwork(bar.trackArtwork, unpack(TRACK_COLOR))
    bar:GetStatusBarTexture():SetAlpha(0)
end

local function UpdateRoundedBarArtwork(bar)
    local width, height = bar:GetWidth(), bar:GetHeight()
    local outerRadius, innerRadius = STYLE.GetBarRadii(height)
    local minimum, maximum = bar:GetMinMaxValues()
    local value = bar:GetValue()
    local fraction = maximum and minimum and value and maximum > minimum
        and math.max(0, math.min(1, (value - minimum) / (maximum - minimum))) or 0
    STYLE.LayoutBarArtwork(bar.borderArtwork, bar, -BORDER_SIZE, BORDER_SIZE,
        width + 2 * BORDER_SIZE, height + 2 * BORDER_SIZE, outerRadius)
    STYLE.LayoutBarArtwork(bar.trackArtwork, bar, 0, 0, width, height, innerRadius)
    STYLE.LayoutBarArtwork(bar.fillArtwork, bar, 0, 0, width, height, innerRadius, fraction)
    STYLE.TintBarArtwork(bar.fillArtwork, bar:GetStatusBarColor())
    bar:GetStatusBarTexture():SetAlpha(0)
end

local function CreateHealthBar(health)
    local bar = CreateFrame("StatusBar", nil, health)
    bar:SetHeight(BAR_HEIGHT)
    bar:SetStatusBarTexture(STYLE.media.white)

    CreateRoundedBarArtwork(bar, true)

    local healthText = bar:CreateFontString(nil, "OVERLAY")
    local percentText = bar:CreateFontString(nil, "OVERLAY")
    for _, text in ipairs({healthText, percentText}) do
        SetPlateTextFont(text, HEALTH_FONT_SIZE)
        text:SetTextColor(1, 1, 1)
        text:SetText("—")
        text:Show()
    end
    healthText:SetPoint("LEFT", bar, "LEFT", 5, 0)
    percentText:SetPoint("RIGHT", bar, "RIGHT", -5, 0)
    bar.healthText, bar.percentText = healthText, percentText
    return bar
end

local function GetRegionScale(region)
    return region.GetEffectiveScale and region:GetEffectiveScale() or region:GetParent():GetEffectiveScale()
end

local function PositionHealthBar(plate, state)
    local width = state.health:GetWidth() * BAR_WIDTH_SCALE
    local plateTop = plate:GetTop()
    if not plateTop or not width or width <= 0 then return false end

    local bar = state.bar
    local offsetY = NAME_OFFSET_Y
    local name = state.name or FindPlateName(nil, plate:GetRegions()) or FindPlateName(nil, state.health:GetRegions())
    state.name = name
    if name then
        local _, nameY = name:GetCenter()
        if nameY then
            local centerDifference = nameY * GetRegionScale(name) - plateTop * plate:GetEffectiveScale()
            offsetY = NAME_OFFSET_Y + centerDifference / bar:GetEffectiveScale()
        end
    end

    if state.width ~= width then
        bar:SetWidth(width)
        state.width = width
    end
    if state.offsetY ~= offsetY then
        bar:SetPoint("CENTER", plate, "TOP", 0, offsetY)
        state.offsetY = offsetY
    end
    return true
end

local function RestoreNativeIndicators(state)
    RestoreNativeCast(state)
    state.classificationHidden = nil
    for icon, original in pairs(state.classificationArt or {}) do
        icon:SetTexCoord(unpack(original.coords))
        icon:SetAlpha(original.alpha)
    end
    state.classificationArt = nil
    if state.nameAlpha ~= nil then
        local alpha = state.nameAlpha
        state.nameAlpha = nil
        state.name:SetAlpha(alpha)
        if state.nameWasShown then state.name:Show() end
        state.nameWasShown = nil
    end
    if state.levelAlpha ~= nil then
        local alpha = state.levelAlpha
        state.levelAlpha = nil
        state.level:SetAlpha(alpha)
        if state.levelWasShown then state.level:Show() end
        state.levelWasShown = nil
    end
    if state.threatCoords then
        state.threat:SetTexCoord(unpack(state.threatCoords))
        state.threatCoords = nil
    end
    if state.highlightAlpha ~= nil then
        local alpha, coords = state.highlightAlpha, state.highlightCoords
        state.highlightAlpha = nil
        state.highlightCoords = nil
        state.highlight:SetAlpha(alpha)
        state.highlight:SetTexCoord(unpack(coords))
    end
end

local function HideOwlBar(state)
    state.castStopped = nil
    ClearPendingIdentity(state.plate)
    HideCastBar(state)
    HideDebuffIcons(state)
    state.auraGUID, state.auraName = nil, nil
    SetArtworkShown(state.hover, false)
    if state.bar then
        SetArtworkShown(state.bar.aggroArtwork, false)
        SetArtworkShown(state.bar.aggroOutline, false)
    end
    if state.leftArrow then
        state.leftArrow:Hide()
        state.rightArrow:Hide()
    end
    if state.bar then state.bar:Hide() end
end

local function CreateTargetArrow(bar, mirrored)
    local arrow = CreateFrame("Frame", nil, bar)
    arrow:SetWidth(TARGET_ARROW_SIZE)
    arrow:SetHeight(TARGET_ARROW_SIZE)
    local coords = STYLE.iconTexCoords.targetChevron
    for _, layer in ipairs({"BACKGROUND", "ARTWORK"}) do
        local texture = arrow:CreateTexture(nil, layer)
        texture:SetTexture(STYLE.media.unitFrameIcons)
        if mirrored then
            texture:SetTexCoord(coords[2], coords[1], coords[3], coords[4])
        else
            texture:SetTexCoord(unpack(coords))
        end
        texture:SetWidth(TARGET_ARROW_SIZE)
        texture:SetHeight(TARGET_ARROW_SIZE)
        local shadow = layer == "BACKGROUND"
        texture:SetPoint("CENTER", arrow, "CENTER", 0, shadow and -1 or 0)
        texture:SetVertexColor(unpack(shadow and TRACK_COLOR or STYLE.colors.selection))
    end
    return arrow
end

local function UpdateTargetArrows(state, selected)
    if selected and not state.leftArrow then
        local left = CreateTargetArrow(state.bar, false)
        local right = CreateTargetArrow(state.bar, true)
        left:SetPoint("RIGHT", state.bar, "LEFT", -TARGET_ARROW_GAP, 0)
        right:SetPoint("LEFT", state.bar, "RIGHT", TARGET_ARROW_GAP, 0)
        state.leftArrow, state.rightArrow = left, right
    end
    if state.leftArrow then
        if selected then
            state.leftArrow:Show()
            state.rightArrow:Show()
        else
            state.leftArrow:Hide()
            state.rightArrow:Hide()
        end
    end
end

local function SuppressName(state)
    if not state.name then return end
    if state.nameAlpha == nil then
        state.nameAlpha = state.name:GetAlpha()
        state.nameWasShown = state.name:IsShown()
    end
    if not state.nameHooked then
        hooksecurefunc(state.name, "Show", function(name)
            if state.nameAlpha ~= nil then name:Hide() end
        end)
        state.nameHooked = true
    end
    state.name:SetAlpha(0)
    state.name:Hide()
end

local function SuppressLevel(state)
    if not state.level then
        local _, _, _, level = FindHealthTextures(state.plate:GetRegions())
        local _, _, _, healthLevel = FindHealthTextures(state.health:GetRegions())
        state.level = level or healthLevel or FindOrderedLevel(state.plate, state.health)
    end
    local level = state.level
    if not level then return end
    if state.levelAlpha == nil then
        state.levelAlpha = level:GetAlpha()
        state.levelWasShown = level:IsShown()
    end
    if not state.levelHooked then
        hooksecurefunc(level, "Show", function(region)
            if state.levelAlpha ~= nil then region:Hide() end
        end)
        hooksecurefunc(level, "SetAlpha", function(region, alpha)
            if state.levelAlpha ~= nil and alpha ~= 0 then region:SetAlpha(0) end
        end)
        state.levelHooked = true
    end
    level:SetAlpha(0)
    level:Hide()
end

local function SuppressClassificationIcons(state)
    state.classificationHidden = true
    state.classificationArt = state.classificationArt or {}
    state.classificationHooked = state.classificationHooked or {}
    for _, icon in ipairs(state.classificationIcons or {}) do
        if not state.classificationArt[icon] then
            state.classificationArt[icon] = {alpha = icon:GetAlpha(), coords = {icon:GetTexCoord()}}
        end
        if not state.classificationHooked[icon] then
            hooksecurefunc(icon, "Show", function(region)
                if state.classificationHidden then
                    region:SetAlpha(0)
                    region:SetTexCoord(0, 0, 0, 0)
                end
            end)
            hooksecurefunc(icon, "SetAlpha", function(region, alpha)
                if state.classificationHidden and alpha ~= 0 then region:SetAlpha(0) end
            end)
            hooksecurefunc(icon, "SetTexCoord", function(region, a, b, c, d)
                if state.classificationHidden and (a ~= 0 or b ~= 0 or c ~= 0 or d ~= 0) then
                    region:SetTexCoord(0, 0, 0, 0)
                end
            end)
            state.classificationHooked[icon] = true
        end
        icon:SetAlpha(0)
        icon:SetTexCoord(0, 0, 0, 0)
    end
end

local function HideNativeIndicators(state)
    SuppressNativeCast(state)
    SuppressClassificationIcons(state)
    local name = state.name or FindPlateName(nil, state.health:GetRegions())
    if name then
        state.name = name
        SuppressName(state)
    end
    if state.highlight then
        local alpha = state.highlight:GetAlpha()
        if state.highlightAlpha == nil or alpha > 0 then state.highlightAlpha = alpha end
        state.highlightCoords = state.highlightCoords or {state.highlight:GetTexCoord()}
        if not state.highlightHooked then
            hooksecurefunc(state.highlight, "Show", function(region)
                if state.highlightAlpha ~= nil then region:SetAlpha(0); region:SetTexCoord(0, 0, 0, 0) end
            end)
            hooksecurefunc(state.highlight, "SetAlpha", function(region, value)
                if state.highlightAlpha ~= nil and value ~= 0 then region:SetAlpha(0) end
            end)
            hooksecurefunc(state.highlight, "SetTexCoord", function(region, a, b, c, d)
                if state.highlightAlpha ~= nil and (a ~= 0 or b ~= 0 or c ~= 0 or d ~= 0) then
                    region:SetTexCoord(0, 0, 0, 0)
                end
            end)
            state.highlightHooked = true
        end
        state.highlight:SetAlpha(0)
        state.highlight:SetTexCoord(0, 0, 0, 0)
    end
    SuppressLevel(state)
    if state.threat then
        state.threatCoords = state.threatCoords or {state.threat:GetTexCoord()}
        state.threat:SetTexCoord(0, 0, 0, 0)
    end
end

local function UpdateAggroGlow(state)
    local native = state.threat
    local red, green
    if native and native:IsShown() then red, green = native:GetVertexColor() end
    local hasAggro = red and red > 0.7 and green < 0.1
    local bar = state.bar
    local height = bar:GetHeight()
    local radius = STYLE.GetBarRadii(height)
    STYLE.LayoutBarArtwork(bar.aggroArtwork, bar, -5, 5, bar:GetWidth() + 10, height + 10, radius + 4)
    STYLE.LayoutBarArtwork(bar.aggroOutline, bar, -2, 2, bar:GetWidth() + 4, height + 4, radius + 1)
    SetArtworkShown(bar.aggroArtwork, hasAggro)
    SetArtworkShown(bar.aggroOutline, hasAggro)
end

local function UpdateMouseoverHighlight(state)
    local native = state.highlight
    if not native then return end
    if not state.hover then
        local hover = STYLE.CreateBarArtwork(state.bar, "OVERLAY")
        state.hover = hover
        state.bar.hoverArtwork = hover
    end

    -- The native shown state drives hover while its artwork stays suppressed.
    local height = state.bar:GetHeight()
    local _, radius = STYLE.GetBarRadii(height)
    STYLE.LayoutBarArtwork(state.hover, state.bar, 0, 0, state.bar:GetWidth(), height, radius)
    STYLE.TintBarArtwork(state.hover, STYLE.colors.hover[1], STYLE.colors.hover[2], STYLE.colors.hover[3],
        HOVER_OPACITY * (state.highlightAlpha or 1))
    SetArtworkShown(state.hover, native:IsShown())
end

local function SuppressNativeHealth(state)
    local fill = state.health:GetStatusBarTexture()
    if fill ~= state.fill then
        state.fill = fill
        state.fillAlpha = fill and fill:GetAlpha()
    end
    if fill then fill:SetAlpha(0) end
    state.border:SetAlpha(0)
end

local function CreateDefaultLookBar(state)
    local bar = CreateFrame("StatusBar", nil, state.health)
    bar:SetAllPoints(state.health)

    local border = bar:CreateTexture(nil, "OVERLAY")
    border:SetAllPoints(state.border)
    border:SetTexture(state.border:GetTexture())
    border:SetTexCoord(state.border:GetTexCoord())
    border:SetBlendMode(state.border:GetBlendMode())
    border:SetAlpha(state.borderAlpha)
    state.defaultBorder = border
    return bar
end

local function UpdateDefaultLookBar(state)
    local bar = state.defaultBar or CreateDefaultLookBar(state)
    state.defaultBar = bar

    local texture = state.fill and state.fill:GetTexture()
    if type(texture) ~= "string" or texture == "" then texture = DEFAULT_HEALTH_TEXTURE end
    if state.defaultTexture ~= texture then
        bar:SetStatusBarTexture(texture)
        state.defaultTexture = texture
    end
    bar:GetStatusBarTexture():SetAlpha(state.fillAlpha or 1)
    if state.border:IsShown() then
        state.defaultBorder:Show()
    else
        state.defaultBorder:Hide()
    end
    return bar
end

local function HideRenderedHealth(state)
    HideOwlBar(state)
    if state.defaultBar then state.defaultBar:Hide() end
end

local function GetPlateReaction(health, name)
    local text = name and name:GetText()
    local red, green, blue = health:GetStatusBarColor()
    -- In 12340 enemy players may use their class colour instead of red/yellow.
    -- Recognize that before NPC colour rules; no target/hover is required.
    for class, color in pairs(RAID_CLASS_COLORS or {}) do
        if math.abs(red - color.r) < 0.01 and math.abs(green - color.g) < 0.01
            and math.abs(blue - color.b) < 0.01 then
            return text and knownReactions[text] or 2, class
        end
    end
    if red > 0.7 and green > 0.7 and blue < 0.3 then return 4 end
    if red > 0.7 and green < 0.3 and blue < 0.3 then return 2 end
    if green > 0.7 and red < 0.3 then return 5 end
    if blue > 0.7 and red < 0.3 and green < 0.3 then return 5 end
    return text and knownReactions[text]
end

local function UsesOwlStyle(health, name)
    local reaction = GetPlateReaction(health, name)
    if reaction then return reaction <= 4 end
    local red, green, blue = health:GetStatusBarColor()
    local hostileOrNeutral = red > 0.7 and blue < 0.3
    local tapped = red > 0.4 and red < 0.7 and math.abs(red - green) < 0.1 and math.abs(green - blue) < 0.1
    return hostileOrNeutral or tapped
end

local function RefreshKnownReactions()
    for _, unit in ipairs({"target", "mouseover", "focus"}) do
        local name = UnitName(unit)
        local reaction = UnitReaction(unit, "player")
        if name and reaction then
            knownReactions[name] = reaction
        end
    end
end

local function UpdateHealthColor(bar, state)
    local reaction, class = GetPlateReaction(state.health, state.name)
    local color = reaction and reaction <= 4 and class and CLASS_COLORS[class] or nil
    if not color and reaction then
        if reaction < 4 then color = REACTION_COLORS.hostile
        elseif reaction == 4 then color = REACTION_COLORS.neutral
        else color = REACTION_COLORS.friendly end
    end

    if color then
        bar:SetStatusBarColor(unpack(color))
    else
        bar:SetStatusBarColor(state.health:GetStatusBarColor())
    end
end

local function FindMouseoverPlate()
    if not UnitCanAttack("player", "mouseover") then return end
    local name = UnitName("mouseover")
    if not name then return end
    local match
    for plate, state in pairs(plates) do
        if plate:IsShown() and state.health:IsShown() and state.highlight and state.highlight:IsShown()
            and state.name and state.name:GetText() == name then
            if match then return end
            match = plate
        end
    end
    return match
end

local function CastSnapshot(cast, now, source)
    if not cast or now >= cast.endTime then return end
    local remaining = math.max(0, cast.endTime - now)
    local fraction = cast.channel and remaining / (cast.endTime - cast.startTime)
        or (now - cast.startTime) / (cast.endTime - cast.startTime)
    return {name = cast.name, icon = cast.icon, remaining = remaining,
        fraction = math.max(0, math.min(1, fraction)), notInterruptible = cast.notInterruptible,
        estimated = cast.estimated, source = source}
end

local function IsKnownCastGUID(guid)
    if not guid then return false end
    for plate, state in pairs(plates) do
        if state.auraGUID == guid and plate:IsShown() and state.bar and state.bar:IsShown() then return true end
    end
    return false
end

local function CastMatches(cast, spellID, spellName)
    return cast and ((cast.spellID and spellID and cast.spellID == spellID)
        or (not cast.spellID and spellName and cast.name == spellName))
end

local function SetCastStopped(guid, stopped)
    for _, state in pairs(plates) do
        if state.auraGUID == guid then state.castStopped = stopped end
    end
end

local function StopTrackedCast(guid, spellName)
    if not guid then return end
    local cast = activeCasts[guid]
    stoppedCasts[guid] = {name = spellName or cast and cast.name, at = GetTime(),
        exactStart = cast and not cast.estimated and cast.startTime or nil}
    activeCasts[guid] = nil
    SetCastStopped(guid, true)
end

-- Original 12340 combat-log layout: 8 common arguments, then spell data.
local function HandleCastCombatLog(_, event, sourceGUID, _, _, destGUID, _, _, spellID, spellName, _, extraID, extraName)
    if event == "UNIT_DIED" or event == "UNIT_DESTROYED" then
        StopTrackedCast(destGUID)
        if destGUID then observedCastTimes[destGUID] = nil end
    elseif event == "SPELL_INTERRUPT" then
        if CastMatches(activeCasts[destGUID], extraID, extraName)
            or (not activeCasts[destGUID] and IsKnownCastGUID(destGUID)) then
            StopTrackedCast(destGUID, extraName)
        end
    elseif event == "SPELL_CAST_FAILED" or event == "SPELL_CAST_SUCCESS" then
        local cast = activeCasts[sourceGUID]
        -- Channel success is its beginning, not its completion.
        if CastMatches(cast, spellID, spellName) and (event ~= "SPELL_CAST_SUCCESS" or not cast.channel) then
            StopTrackedCast(sourceGUID, spellName)
        end
    elseif event == "SPELL_CAST_START" and sourceGUID ~= playerGUID and IsKnownCastGUID(sourceGUID) and spellID then
        SetCastStopped(sourceGUID, nil)
        -- Preserve the stopped unit snapshot until unit API actually advances;
        -- the previous cast may remain there after this new START arrives.
        -- GetSpellInfo's cast time is return SEVEN in 3.3.5a (milliseconds).
        local name, _, icon, _, _, _, baseMS = GetSpellInfo(spellID)
        name = spellName or name
        local learned = observedCastTimes[sourceGUID] and observedCastTimes[sourceGUID][name]
        local duration = baseMS and baseMS > 0 and baseMS / 1000 or learned and learned.duration
        if not duration or duration <= 0 then activeCasts[sourceGUID] = nil; return end
        local now = GetTime()
        activeCasts[sourceGUID] = {name = name, spellID = spellID, icon = icon or learned and learned.icon,
            startTime = now, endTime = now + duration, channel = false, estimated = true, notInterruptible = false}
    end
end

local function ReadNativeCast(state)
    local native = state.nativeCast
    if not native or not native:IsShown() then state.castStopped = nil; return end
    if state.castStopped then return end
    local minimum, maximum = native:GetMinMaxValues()
    local value = native:GetValue()
    if not value or not minimum or not maximum or maximum <= minimum then return end
    local spellName = ""
    for _, region in ipairs({native:GetRegions()}) do
        if region:GetObjectType() == "FontString" and region:IsShown() then
            local text = region:GetText()
            if text and text ~= "" and not text:match("^%s*[%d%.,]") then spellName = text; break end
        end
    end
    local icon = state.nativeCastIcon
    local texture = icon and icon:GetObjectType() == "Texture" and icon:IsShown() and icon:GetTexture() or nil
    return {name = spellName, icon = texture,
        fraction = math.max(0, math.min(1, (value - minimum) / (maximum - minimum))),
        notInterruptible = state.nativeCastShield and state.nativeCastShield:IsShown(), source = "native"}
end

local function ReadPlateCast(state, unit, now)
    if unit then
        local guid = UnitGUID(unit)
        local name, _, _, texture, startMS, endMS, _, _, protected = UnitCastingInfo(unit)
        local channel = false
        if not name then
            name, _, _, texture, startMS, endMS, _, protected = UnitChannelInfo(unit)
            channel = true
        end
        if not name or not startMS or not endMS or endMS <= startMS or now >= endMS / 1000 then
            if guid and activeCasts[guid] then StopTrackedCast(guid) end
            state.castStopped = true
            return
        end
        local startTime, endTime = startMS / 1000, endMS / 1000
        local stopped = guid and stoppedCasts[guid]
        if stopped and (not stopped.name or stopped.name == name)
            and ((stopped.exactStart and math.abs(stopped.exactStart - startTime) < 0.0001)
                or (not stopped.exactStart and startTime <= stopped.at)) then
            state.castStopped = not activeCasts[guid] or nil
            return CastSnapshot(activeCasts[guid], now, "cached")
        end
        local cast = {name = name, icon = texture, startTime = startTime, endTime = endTime,
            channel = channel, notInterruptible = protected or false}
        state.castStopped = nil
        if guid then
            stoppedCasts[guid] = nil
            activeCasts[guid] = cast
            if not channel then
                observedCastTimes[guid] = observedCastTimes[guid] or {}
                observedCastTimes[guid][name] = {duration = endTime - startTime, icon = texture}
            end
        end
        return CastSnapshot(cast, now, "unit")
    end

    local guid = state.auraGUID
    local cached = guid and CastSnapshot(activeCasts[guid], now, "cached")
    local native = ReadNativeCast(state)
    -- Unit/CLEU snapshots have identity and ordering. Native art can still show
    -- the previous spell for a frame, so it must not overwrite a live snapshot.
    return cached or native
end

local function CreatePlateCastBar(hp)
    local bar = CreateFrame("StatusBar", nil, hp)
    bar:SetHeight(CAST_HEIGHT)
    bar:SetStatusBarTexture(STYLE.media.white)
    bar:SetStatusBarColor(unpack(CAST_COLOR))
    bar:SetMinMaxValues(0, 1)
    bar:SetPoint("TOPLEFT", hp, "BOTTOMLEFT", 0, -CAST_OFFSET_Y)
    CreateRoundedBarArtwork(bar)
    local icon = CreateFrame("Frame", nil, bar)
    icon:SetWidth(CAST_ICON_SIZE)
    icon:SetHeight(CAST_ICON_SIZE)
    icon:SetPoint("RIGHT", bar, "LEFT", -4, 0)
    icon:SetBackdrop({bgFile = STYLE.media.white, edgeFile = STYLE.media.white, edgeSize = 1})
    icon:SetBackdropColor(TRACK_COLOR[1], TRACK_COLOR[2], TRACK_COLOR[3], 1)
    icon:SetBackdropBorderColor(TRACK_COLOR[1], TRACK_COLOR[2], TRACK_COLOR[3], 1)
    local image = icon:CreateTexture(nil, "ARTWORK")
    image:SetPoint("TOPLEFT", icon, "TOPLEFT", 1, -1)
    image:SetPoint("BOTTOMRIGHT", icon, "BOTTOMRIGHT", -1, 1)
    image:SetTexCoord(0.07, 0.93, 0.07, 0.93)
    local name = bar:CreateFontString(nil, "OVERLAY")
    local time = bar:CreateFontString(nil, "OVERLAY")
    for _, text in ipairs({name, time}) do
        SetPlateTextFont(text, CAST_FONT_SIZE)
        text:SetTextColor(1, 1, 1)
        text:SetHeight(CAST_HEIGHT)
        text:SetText("")
        text:Show()
    end
    name:SetPoint("LEFT", bar, "LEFT", 4, 0)
    name:SetJustifyH("LEFT")
    time:SetPoint("RIGHT", bar, "RIGHT", -4, 0)
    time:SetWidth(28)
    time:SetJustifyH("RIGHT")
    bar.nameText, bar.timeText, bar.iconFrame, bar.iconImage = name, time, icon, image
    hp.castBar = bar
    return bar
end

local function UpdateCastBar(state, unit, now)
    local hp = state.bar
    if not hp or not hp:IsShown() or state.auraConflict then HideCastBar(state); return end
    if unit and (not state.auraGUID or state.auraGUID ~= UnitGUID(unit)) then HideCastBar(state); return end
    local data = ReadPlateCast(state, unit, now)
    if not data then HideCastBar(state); return end
    local bar = hp.castBar or CreatePlateCastBar(hp)
    bar:SetWidth(hp:GetWidth())
    bar.nameText:SetWidth(math.max(1, hp:GetWidth() - 40))
    bar:SetValue(data.fraction)
    UpdateRoundedBarArtwork(bar)
    bar.nameText:SetText(data.name or "")
    bar.timeText:SetText(data.remaining and (data.estimated and "~" or "")
        .. string.format("%.1f", data.remaining):gsub("%.", ",") .. "с" or "")
    bar.notInterruptible, bar.dataSource = data.notInterruptible, data.source
    if data.icon and data.icon ~= "" then
        bar.iconImage:SetTexture(data.icon)
        bar.iconFrame:Show()
    else
        bar.iconFrame:Hide()
    end
    bar:Show()
end

local function UpdateHealthText(state, unit)
    local bar = state.bar
    if not bar or not bar:IsShown() then return end
    local minimum, maximum = state.health:GetMinMaxValues()
    local value = state.health:GetValue()
    local ratio
    if value and minimum and maximum and maximum > minimum then
        ratio = math.max(0, math.min(1, (value - minimum) / (maximum - minimum)))
    end

    local absolute
    if unit then
        local current, maxHealth = UnitHealth(unit), UnitHealthMax(unit)
        if current and maxHealth and maxHealth > 0 then
            absolute = math.max(0, math.min(current, maxHealth))
        end
    end
    -- Stock plates may report only 0..100. Never label that scale as actual HP.
    if not absolute and ratio and minimum == 0 and maximum > 100 then
        absolute = math.max(0, math.min(value, maximum))
    end
    bar.healthText:SetText(STYLE.FormatNumber(absolute))
    bar.percentText:SetText(ratio and string.format("%d%%", math.floor(ratio * 100 + 0.5)) or "—")
end

-- Aura acquisition, identity and rendering are separate: a plate name alone
-- never binds another creature's effects to an anonymous 12340 nameplate.
local function ReadOwnDebuffs(unit, guid)
    local previous = ownDebuffs[guid] or {}
    local snapshot = {}
    for index = 1, 40 do
        local name, _, texture, count, _, duration, expiration, caster, _, _, spellID = UnitDebuff(unit, index)
        if not name then break end
        if caster == "player" and texture then
            local key = spellID or name
            local old = previous[key]
            if not old then auraSerial = auraSerial + 1 end
            snapshot[key] = {
                key = key, spellID = spellID, name = name, texture = texture,
                count = count or 0, duration = duration or 0, expires = expiration or 0,
                order = old and old.order or auraSerial,
            }
        end
    end
    if UnitGUID(unit) == guid then
        ownDebuffs[guid] = next(snapshot) and snapshot or nil
    end
end

local function ObserveOwnDebuffs(plate, unit, now, refresh)
    if not plate then identityPending[unit] = nil; return end
    local state = plates[plate]
    if not state.bar or not state.bar:IsShown() then return end
    local guid = UnitGUID(unit)
    if not guid then return end
    -- Unit tokens can change a frame before native alpha/highlight follows.
    -- Keep an identity confirmed during this continuous plate lifetime.
    if state.auraGUID and state.auraGUID ~= guid then return end
    local changed = state.auraGUID ~= guid
    if changed then
        local name = state.name and state.name:GetText()
        local matches, previousOwner = 0, nil
        for otherPlate, otherState in pairs(plates) do
            if otherPlate:IsShown() and otherState.health:IsShown() and otherState.name
                and otherState.name:GetText() == name then matches = matches + 1 end
            if otherPlate ~= plate and otherState.auraGUID == guid then previousOwner = otherState end
        end
        if previousOwner and not previousOwner.inferredBy then return end
        if matches > 1 or previousOwner then
            -- Alpha and highlight may lag the unit token. Require consecutive observations.
            local candidate = identityPending[unit]
            if not candidate or candidate.plate ~= plate or candidate.guid ~= guid
                or candidate.frame ~= updateFrame - 1 then
                identityPending[unit] = {plate = plate, guid = guid, frame = updateFrame}
                return
            end
        end
        if previousOwner then
            -- An uncorroborated same-name inference may have followed stale native art.
            previousOwner.auraGUID, previousOwner.auraName, previousOwner.inferredBy = nil, nil, nil
            previousOwner.castStopped = nil
        end
        state.inferredBy = matches > 1 and unit or nil
        state.auraGUID = guid
        state.auraName = name
        identityPending[unit] = nil
    elseif state.inferredBy and state.inferredBy ~= unit then
        -- Both target alpha and mouseover highlight have identified the same GUID here.
        state.inferredBy = nil
    end
    if changed or refresh then ReadOwnDebuffs(unit, guid) end
end

local function PruneOwnDebuffs(now)
    for guid, effects in pairs(ownDebuffs) do
        for key, aura in pairs(effects) do
            if aura.expires > 0 and aura.expires <= now then effects[key] = nil end
        end
        if not next(effects) then ownDebuffs[guid] = nil end
    end
end

local function CreateDebuffIcon(bar, index)
    local icon = CreateFrame("Frame", nil, bar)
    icon:SetWidth(DEBUFF_SIZE)
    icon:SetHeight(DEBUFF_SIZE)
    icon:SetBackdrop({bgFile = STYLE.media.white, edgeFile = STYLE.media.white, edgeSize = 1})
    icon:SetBackdropColor(TRACK_COLOR[1], TRACK_COLOR[2], TRACK_COLOR[3], 1)
    icon:SetBackdropBorderColor(TRACK_COLOR[1], TRACK_COLOR[2], TRACK_COLOR[3], 1)
    local image = icon:CreateTexture(nil, "ARTWORK")
    image:SetPoint("TOPLEFT", icon, "TOPLEFT", 1, -1)
    image:SetPoint("BOTTOMRIGHT", icon, "BOTTOMRIGHT", -1, 1)
    image:SetTexCoord(0.07, 0.93, 0.07, 0.93)
    local timer = icon:CreateFontString(nil, "OVERLAY")
    SetPlateTextFont(timer, DEBUFF_FONT_SIZE)
    timer:SetTextColor(1, 1, 1)
    timer:SetPoint("CENTER", icon, "CENTER", 0, 0)
    timer:SetText("")
    timer:Show()
    icon.image, icon.timer = image, timer
    bar.debuffIcons[index] = icon
    return icon
end

local function FormatDebuffTime(expires, now)
    if expires <= 0 then return "" end
    local seconds = math.max(0, math.ceil(expires - now))
    if seconds >= 60 then return string.format("%d:%02d", math.floor(seconds / 60), seconds % 60) end
    return tostring(seconds)
end

local function UpdateDebuffIcons(state, now)
    local bar = state.bar
    if state.auraConflict or not bar or not bar:IsShown() then
        HideDebuffIcons(state)
        return
    end
    if state.auraName and (not state.name or state.name:GetText() ~= state.auraName) then
        state.auraGUID, state.auraName = nil, nil
    end
    local effects = state.auraGUID and ownDebuffs[state.auraGUID]
    if not effects then
        HideDebuffIcons(state)
        return
    end
    local visible = {}
    for _, aura in pairs(effects) do
        if aura.expires <= 0 or aura.expires > now then visible[#visible + 1] = aura end
    end
    table.sort(visible, function(a, b) return a.order < b.order end)
    bar.debuffIcons = bar.debuffIcons or {}
    local columns = math.max(1, math.floor((bar:GetWidth() + DEBUFF_GAP) / (DEBUFF_SIZE + DEBUFF_GAP)))
    for index, aura in ipairs(visible) do
        local icon = bar.debuffIcons[index] or CreateDebuffIcon(bar, index)
        local column = (index - 1) % columns
        local row = math.floor((index - 1) / columns)
        icon:SetPoint("BOTTOMLEFT", bar, "TOPLEFT", column * (DEBUFF_SIZE + DEBUFF_GAP), DEBUFF_OFFSET_Y + row * (DEBUFF_SIZE + DEBUFF_GAP))
        if icon.auraTexture ~= aura.texture then
            icon.image:SetTexture(aura.texture)
            icon.auraTexture = aura.texture
        end
        local text = FormatDebuffTime(aura.expires, now)
        if icon.timeText ~= text then
            icon.timer:SetText(text)
            icon.timeText = text
        end
        icon:Show()
    end
    for index = #visible + 1, #bar.debuffIcons do bar.debuffIcons[index]:Hide() end
end

local function HandleAuraCombatLog(_, event, sourceGUID, _, _, destGUID, _, _, spellID, spellName, _, auraType, amount)
    if not destGUID then return end
    if event == "UNIT_DIED" or event == "UNIT_DESTROYED" then
        ownDebuffs[destGUID] = nil
        return
    end
    if not playerGUID or sourceGUID ~= playerGUID or auraType ~= "DEBUFF" then return end
    local effects = ownDebuffs[destGUID]
    local key = effects and effects[spellID] and spellID or spellName
    local aura = effects and key and effects[key]
    if not aura and spellID and (event == "SPELL_AURA_APPLIED" or event == "SPELL_AURA_REFRESH"
        or event == "SPELL_AURA_APPLIED_DOSE") then
        local name, _, texture = GetSpellInfo(spellID)
        if name and texture then
            auraSerial = auraSerial + 1
            key = spellID
            effects = effects or {}
            aura = {key = key, spellID = spellID, name = name, texture = texture,
                count = amount or 1, duration = 0, expires = 0, order = auraSerial}
            effects[key] = aura
            ownDebuffs[destGUID] = effects
        end
    end
    if not aura then return end
    if event == "SPELL_AURA_REMOVED" or event == "SPELL_AURA_BROKEN"
        or (event == "SPELL_AURA_REMOVED_DOSE" and amount == 0) then
        effects[key] = nil
    elseif event == "SPELL_AURA_REFRESH" or event == "SPELL_AURA_APPLIED" then
        -- Off-target refresh uses the last measured duration for this effect.
        -- The next target/mouseover snapshot replaces it with the exact expiry.
        if aura.duration > 0 then aura.expires = GetTime() + aura.duration end
    elseif event == "SPELL_AURA_APPLIED_DOSE" or event == "SPELL_AURA_REMOVED_DOSE" then
        aura.count = amount or aura.count
    end
    if not next(effects) then ownDebuffs[destGUID] = nil end
end

local function UpdateHealthBar(plate, state)
    local health = state.health
    if not plate:IsShown() or not health:IsShown() then
        HideRenderedHealth(state)
        return true
    end
    SuppressNativeHealth(state)

    local bar
    if UsesOwlStyle(health, state.name) then
        if state.defaultBar then state.defaultBar:Hide() end
        state.bar = state.bar or CreateHealthBar(health)
        HideNativeIndicators(state)
        if not PositionHealthBar(plate, state) then
            state.bar:Hide()
            return false
        end
        UpdateAggroGlow(state)
        UpdateMouseoverHighlight(state)
        bar = state.bar
    else
        HideOwlBar(state)
        RestoreNativeIndicators(state)
        bar = UpdateDefaultLookBar(state)
    end

    bar:SetMinMaxValues(health:GetMinMaxValues())
    bar:SetValue(health:GetValue())
    UpdateHealthColor(bar, state)
    if bar == state.bar then UpdateRoundedBarArtwork(bar) end
    bar:Show()
    return true
end

local function TrackPlate(plate, state)
    state.plate = plate
    plates[plate] = state
    state.borderAlpha = state.border:GetAlpha()
    state.name = FindPlateName(nil, plate:GetRegions()) or FindPlateName(nil, state.health:GetRegions())

    local function OnShow()
        ClearPendingIdentity(plate)
        state.auraGUID, state.auraName = nil, nil
        HideDebuffIcons(state)
        SuppressNativeHealth(state)
        if UsesOwlStyle(state.health, state.name) or state.highlightAlpha ~= nil then
            HideNativeIndicators(state)
        end
        pendingPlates[plate] = state
    end
    local function OnHide()
        pendingPlates[plate] = nil
        HideRenderedHealth(state)
    end

    plate:HookScript("OnShow", OnShow)
    plate:HookScript("OnHide", OnHide)
    state.health:HookScript("OnShow", OnShow)
    state.health:HookScript("OnHide", OnHide)
    OnShow()
end

local function DiscoverPlates(force)
    local count = WorldFrame:GetNumChildren()
    if not force and count == childCount then return end
    childCount = count

    for _, plate in ipairs({WorldFrame:GetChildren()}) do
        if not plates[plate] and plate:GetObjectType() == "Frame" and not plate:GetName() then
            local health, cast = plate:GetChildren()
            if health and cast and health:GetObjectType() == "StatusBar" and cast:GetObjectType() == "StatusBar" then
                local border, highlight, threat, level, icons = FindHealthTextures(plate:GetRegions())
                local healthBorder, healthHighlight, healthThreat, healthLevel, healthIcons = FindHealthTextures(health:GetRegions())
                if border or healthBorder then
                    for _, icon in ipairs(healthIcons) do icons[#icons + 1] = icon end
                    local castRegions, castIcon, castShield = FindCastRegions(plate)
                    TrackPlate(plate, {
                        health = health,
                        nativeCast = cast, castRegions = castRegions, nativeCastIcon = castIcon, nativeCastShield = castShield,
                        border = border or healthBorder,
                        highlight = highlight or healthHighlight or FindOrderedHighlight(plate, health),
                        threat = threat or healthThreat,
                        level = level or healthLevel,
                        classificationIcons = icons,
                    })
                end
            end
        end
    end
end

local elapsed = 0
local driver = CreateFrame("Frame")
driver:RegisterEvent("UNIT_AURA")
driver:RegisterEvent("PLAYER_TARGET_CHANGED")
driver:RegisterEvent("UPDATE_MOUSEOVER_UNIT")
driver:RegisterEvent("PLAYER_ENTERING_WORLD")
driver:RegisterEvent("COMBAT_LOG_EVENT_UNFILTERED")
driver:SetScript("OnEvent", function(_, event, ...)
    if event == "COMBAT_LOG_EVENT_UNFILTERED" then
        HandleAuraCombatLog(...)
        HandleCastCombatLog(...)
    elseif event == "PLAYER_ENTERING_WORLD" then
        ownDebuffs = {}
        activeCasts, stoppedCasts, observedCastTimes = {}, {}, {}
        identityPending = {}
        playerGUID = UnitGUID("player")
        for _, state in pairs(plates) do
            state.auraGUID, state.auraName = nil, nil
            HideDebuffIcons(state)
        end
        auraDirty = true
    elseif event ~= "UNIT_AURA" or (...) == "target" or (...) == "mouseover" then
        if event == "PLAYER_TARGET_CHANGED" then identityPending.target = nil end
        if event == "UPDATE_MOUSEOVER_UNIT" then identityPending.mouseover = nil end
        auraDirty = true
    end
end)
driver:SetScript("OnUpdate", function(_, delta)
    updateFrame = updateFrame + 1
    elapsed = elapsed + delta
    local refresh = elapsed >= UPDATE_INTERVAL
    DiscoverPlates(refresh)
    if refresh or next(pendingPlates) then
        if refresh then elapsed = 0 end
        RefreshKnownReactions()
        for plate, state in pairs(refresh and plates or pendingPlates) do
            if UpdateHealthBar(plate, state) then
                pendingPlates[plate] = nil
            else
                pendingPlates[plate] = state
            end
        end
    end

    local targetPlate = FindAttackableTargetPlate()
    local mouseoverPlate = FindMouseoverPlate()
    local now = GetTime()
    local refreshAuras = refresh or auraDirty
    local targetGUID = targetPlate and UnitGUID("target")
    local mouseoverGUID = mouseoverPlate and UnitGUID("mouseover")
    local conflictingGUIDs = targetPlate and targetPlate == mouseoverPlate
        and targetGUID and mouseoverGUID and targetGUID ~= mouseoverGUID
    local conflictingPlates = targetPlate and mouseoverPlate and targetPlate ~= mouseoverPlate
        and targetGUID and targetGUID == mouseoverGUID
    if conflictingGUIDs or conflictingPlates then
        identityPending.target, identityPending.mouseover = nil, nil
        for _, plate in ipairs({targetPlate, mouseoverPlate}) do
            local state = plates[plate]
            -- A contradictory observation does not invalidate an identity
            -- already confirmed during this plate's continuous lifetime.
            state.auraConflict = true
            HideDebuffIcons(state)
        end
    else
        ObserveOwnDebuffs(targetPlate, "target", now, refreshAuras)
        ObserveOwnDebuffs(mouseoverPlate, "mouseover", now, refreshAuras)
    end
    if refreshAuras then PruneOwnDebuffs(now) end
    if refresh then
        for guid, cast in pairs(activeCasts) do
            -- Keep the last spell's identity after its timer expires so that a
            -- delayed interrupt/success can still stop a remaining native bar.
            if not IsKnownCastGUID(guid) then activeCasts[guid] = nil end
        end
        for guid in pairs(stoppedCasts) do
            if not IsKnownCastGUID(guid) then stoppedCasts[guid] = nil end
        end
        for guid in pairs(observedCastTimes) do
            if not IsKnownCastGUID(guid) then observedCastTimes[guid] = nil end
        end
    end
    auraDirty = conflictingGUIDs or conflictingPlates or false
    for plate, state in pairs(plates) do
        -- Names and selection can change between throttled HP updates.
        if state.nameAlpha ~= nil then SuppressName(state) end
        if state.highlightAlpha ~= nil then
            state.highlight:SetAlpha(0)
            state.highlight:SetTexCoord(0, 0, 0, 0)
        end
        if state.classificationHidden then
            SuppressClassificationIcons(state)
            SuppressLevel(state)
        end
        UpdateDebuffIcons(state, now)
        local unit
        if state.auraGUID and not state.auraConflict then
            if plate == targetPlate and state.auraGUID == targetGUID then
                unit = "target"
            elseif plate == mouseoverPlate and state.auraGUID == mouseoverGUID then
                unit = "mouseover"
            end
        end
        UpdateTargetArrows(state, unit == "target" and state.bar and state.bar:IsShown())
        UpdateHealthText(state, unit)
        if state.castSuppressed then SuppressNativeCast(state) end
        UpdateCastBar(state, plate == targetPlate and "target" or plate == mouseoverPlate and "mouseover" or nil, now)
        state.auraConflict = nil
    end
end)

local function PrintPlatePosition(label, region, originX, originY)
    if not region then return end
    local x, y = region:GetCenter()
    local top = region:GetTop()
    if not x or not y or not top then return end
    local scale = GetRegionScale(region)
    DEFAULT_CHAT_FRAME:AddMessage(string.format("%s  X %+.1f  Y %+.1f  Top %+.1f", label,
        x * scale - originX, y * scale - originY, top * scale - originY))
end

SLASH_OWLTARGET1 = "/owltarget"
SlashCmdList.OWLTARGET = function()
    DiscoverPlates(true)
    local targetName = UnitName("target")
    local target = FindAttackableTargetPlate()
    DEFAULT_CHAT_FRAME:AddMessage("OwlTarget: " .. tostring(targetName) .. " | attackable="
        .. tostring(UnitCanAttack("player", "target")) .. " | matched=" .. tostring(target ~= nil)
        .. " | reaction=" .. tostring(UnitReaction("target", "player")))

    local count = 0
    for plate, state in pairs(plates) do
        if plate:IsShown() and state.health:IsShown() then
            local name = state.name or FindPlateName(nil, plate:GetRegions()) or FindPlateName(nil, state.health:GetRegions())
            local text = name and name:GetText()
            local red, green, blue = state.health:GetStatusBarColor()
            DEFAULT_CHAT_FRAME:AddMessage(string.format("Plate %s | alpha=%.3f | nameMatch=%s | HP=%s | arrows=%s | RGB=%.2f %.2f %.2f",
                tostring(text), plate:GetAlpha(), tostring(text == targetName), tostring(state.bar and state.bar:IsShown()),
                tostring(state.leftArrow and state.leftArrow:IsShown()), red, green, blue))
            count = count + 1
            if count == 8 then break end
        end
    end
    DEFAULT_CHAT_FRAME:AddMessage("OwlTarget: visible=" .. count)
end

SLASH_OWLPLATEPOS1 = "/owlplatepos"
SlashCmdList.OWLPLATEPOS = function()
    DiscoverPlates()
    local plate, name = FindAttackableTargetPlate()
    local x, y
    if plate then x, y = plate:GetCenter() end
    if not x or not y then
        DEFAULT_CHAT_FRAME:AddMessage("OwlPlate: select one visible attackable target to inspect.")
        return
    end

    local scale = plate:GetEffectiveScale()
    local originX, originY = x * scale, y * scale
    local state = plates[plate]
    DEFAULT_CHAT_FRAME:AddMessage("OwlPlate: " .. name:GetText() .. " | origin: plate center")
    PrintPlatePosition("Native HP", state.health, originX, originY)
    PrintPlatePosition("Owl HP", state.bar, originX, originY)
    PrintPlatePosition("Native name", name, originX, originY)
end
