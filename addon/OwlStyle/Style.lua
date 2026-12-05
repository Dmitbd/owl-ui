-- Shared styles and pure formatting. Game state and frame lifecycle belong to each addon.
OwlStyle = {
    colors = {
        reaction = {
            hostile = {199 / 255, 64 / 255, 64 / 255}, -- #C74040
            neutral = {217 / 255, 196 / 255, 92 / 255}, -- #D9C45C
            friendly = {74 / 255, 173 / 255, 74 / 255}, -- #4AAD4A
        },
        class = {
            WARRIOR = {185 / 255, 154 / 255, 124 / 255}, -- #B99A7C
            PALADIN = {204 / 255, 128 / 255, 158 / 255}, -- #CC809E
            HUNTER = {145 / 255, 171 / 255, 112 / 255}, -- #91AB70
            ROGUE = {217 / 255, 196 / 255, 92 / 255}, -- #D9C45C
            PRIEST = {216 / 255, 216 / 255, 207 / 255}, -- #D8D8CF
            DEATHKNIGHT = {182 / 255, 65 / 255, 83 / 255}, -- #B64153
            SHAMAN = {78 / 255, 127 / 255, 168 / 255}, -- #4E7FA8
            MAGE = {112 / 255, 181 / 255, 196 / 255}, -- #70B5C4
            WARLOCK = {149 / 255, 128 / 255, 186 / 255}, -- #9580BA
            DRUID = {181 / 255, 110 / 255, 69 / 255}, -- #B56E45
        },
        cast = {181 / 255, 110 / 255, 69 / 255},
        track = {27 / 255, 16 / 255, 19 / 255},
        aggro = {248 / 255, 91 / 255, 71 / 255},
        selection = {1, 1, 1},
        hover = {1, 1, 1},
    },
    media = {
        healthFont = "Interface\\AddOns\\OwlStyle\\Media\\Fonts\\Play-Bold.ttf",
        white = "Interface\\Buttons\\WHITE8X8",
        statusBar = "Interface\\TargetingFrame\\UI-StatusBar",
        border = "interface\\tooltips\\nameplate-border",
        unitFrameIcons = "Interface\\AddOns\\OwlStyle\\Media\\Icons\\UnitFrames.tga",
        unitFrameIcons32 = "Interface\\AddOns\\OwlStyle\\Media\\Icons\\UnitFrames32.tga",
        unitFrameBar = "Interface\\AddOns\\OwlStyle\\Media\\Textures\\UnitFrameBar.tga",
        raidTargetIcons = "Interface\\TargetingFrame\\UI-RaidTargetingIcons",
        petHappiness = "Interface\\PetPaperDollFrame\\UI-PetHappiness",
    },
}

OwlStyle.readyCheckTextures = {
    ready = "Interface\\RaidFrame\\ReadyCheck-Ready",
    notready = "Interface\\RaidFrame\\ReadyCheck-NotReady",
    waiting = "Interface\\RaidFrame\\ReadyCheck-Waiting",
}

-- Visible pixel bounds (left, right, top, bottom) in each 64x64 client texture.
OwlStyle.pvpIcons = {
    Alliance = {texture = "Interface\\TargetingFrame\\UI-PVP-Alliance", bounds = {7/64, 33/64, 2/64, 41/64}},
    Horde = {texture = "Interface\\TargetingFrame\\UI-PVP-Horde", bounds = {1/64, 39/64, 1/64, 39/64}},
    FFA = {texture = "Interface\\TargetingFrame\\UI-PVP-FFA", bounds = {7/64, 33/64, 0, 41/64}},
}

-- The stock happiness atlas orders its faces from happy to unhappy.
OwlStyle.petHappinessTexCoords = {
    {48/128, 72/128, 0, 23/64},
    {24/128, 48/128, 0, 23/64},
    {0, 24/128, 0, 23/64},
}

local colors = OwlStyle.colors
colors.difficulty = {
    trivial = {143 / 255, 150 / 255, 153 / 255}, -- #8F9699
    standard = colors.reaction.friendly,
    difficult = colors.reaction.neutral,
    verydifficult = colors.cast,
    impossible = colors.reaction.hostile,
}
colors.swing = colors.difficulty.trivial
colors.tapped = colors.difficulty.trivial
colors.threat = {
    [0] = colors.track,
    [1] = colors.difficulty.difficult,
    [2] = colors.difficulty.verydifficult,
    [3] = colors.difficulty.impossible,
}
colors.resource = {
    MANA = {79 / 255, 115 / 255, 161 / 255}, -- #4F73A1
    ENERGY = colors.reaction.neutral,
    RAGE = colors.reaction.hostile,
    FOCUS = colors.cast,
    RUNIC_POWER = colors.class.MAGE,
}
colors.playerCast = {
    cast = colors.cast, channel = colors.resource.MANA,
    complete = colors.reaction.friendly, failed = colors.reaction.hostile,
    latency = colors.reaction.hostile,
}
colors.threatGauge = {
    [0] = colors.difficulty.trivial,
    [1] = colors.threat[1],
    [2] = colors.threat[2],
    [3] = colors.threat[3],
}
colors.frameCombat = {
    combat = colors.reaction.neutral,
    warning = colors.cast,
    aggro = colors.reaction.hostile,
}

-- Appearance only; class aura data and lifecycle belong to OwlUnitFrames.
colors.procGlow = {1, 209/255, 92/255} -- #FFD15C: class procs, active gear and gear readiness
OwlStyle.playerProcs = {
    importantSize=40, normalSize=30, gap=4, offset=16, equipmentGap=16,
    timeFontSize=12, countFontSize=9, glowExtent=6, glowAlpha=0.55,
}

OwlStyle.targetAuras = {buffOffset=26}

OwlStyle.actionBars = {buttonSize=35, gap=4, resourceOffset=16, blockOffset=16}
OwlStyle.bottomInterface = {menuGap=4, menuWidth=28, menuHeight=58, formSize=30}
OwlStyle.bindingUI = {width=540, height=128, top=40, inset=16, buttonWidth=160, buttonHeight=24}
OwlStyle.equipmentUI = {
    width=389, inset=16, inputWidth=349, controlHeight=24, rows=3, rowHeight=88, iconSize=30,
    itemY=132, auraY=228, submitY=300, statusY=332, listY=404,
    loadingHeight=6, loadingSegment=48,
}

OwlStyle.effects = {
    threatHalo = {
        iconRadius = 1.5, iconAlpha = 0.06,
        textInnerRadiusRatio = 0.1, textOuterRadiusRatio = 1/6,
        textInnerAlpha = 0.14, textOuterAlpha = 0.05,
    },
}

-- Normalized cells in the 4-by-4 UnitFrames texture atlas.
OwlStyle.iconTexCoords = {
    damage = {0, 0.25, 0, 0.25},
    tank = {0.25, 0.5, 0, 0.25},
    healer = {0.5, 0.75, 0, 0.25},
    leader = {0.75, 1, 0, 0.25},
    assistant = {0, 0.25, 0.25, 0.5},
    loot = {0.25, 0.5, 0.25, 0.5},
    maintank = {0.5, 0.75, 0.25, 0.5},
    mainassist = {0.75, 1, 0.25, 0.5},
    combat = {0, 0.25, 0.5, 0.75},
    rest = {0.25, 0.5, 0.5, 0.75},
    afk = {0.5, 0.75, 0.5, 0.75},
    dnd = {0.75, 1, 0.5, 0.75},
    threatGauge = {0, 0.25, 0.75, 1},
    threatNeedle = {0.25, 0.5, 0.75, 1},
    targetChevron = {0.5, 0.75, 0.75, 1},
}

-- Leader and loot use the approved 32px artwork; other glyphs keep the 64px atlas.
OwlStyle.iconTextures = {
    leader = OwlStyle.media.unitFrameIcons32,
    loot = OwlStyle.media.unitFrameIcons32,
}

-- Slice boundaries in the 128-by-128 UnitFrameBar texture atlas.
local glowTexCoords = {0, 32/128, 64/128, 96/128}
OwlStyle.unitFrameBarTexCoords = {
    rounded = {u = {112/128, 116/128, 124/128, 1}, v = {0, 4/128, 12/128, 16/128}},
    glow = {u = glowTexCoords, v = glowTexCoords},
}

OwlStyle.barShape = {border = 1, referenceHeight = 8, referenceRadius = 2}

function OwlStyle.GetBarRadii(height)
    if type(height) ~= "number" or height ~= height or height <= 0 or height == math.huge then return 0, 0 end
    local shape = OwlStyle.barShape
    local radius = math.floor(shape.referenceRadius * math.sqrt(height / shape.referenceHeight) + 0.5)
    radius = math.min(height / 2, math.max(1, radius))
    return radius, math.max(0, radius - shape.border)
end

-- Texture-only drawing primitives; consumers own frames, values, events and visibility.
function OwlStyle.CreateBarArtwork(owner, layer, shape)
    local coordinates = OwlStyle.unitFrameBarTexCoords[shape or "rounded"]
    local textures = {coordinates = coordinates}
    for row = 1, 3 do
        for column = 1, 3 do
            local texture = owner:CreateTexture(nil, layer)
            texture:SetTexture(OwlStyle.media.unitFrameBar)
            texture:SetTexCoord(coordinates.u[column], coordinates.u[column + 1],
                coordinates.v[row], coordinates.v[row + 1])
            textures[#textures + 1] = texture
        end
    end
    return textures
end

function OwlStyle.LayoutBarArtwork(textures, owner, x, y, width, height, radius, fraction, startFraction)
    local progress = fraction == nil and 1 or math.max(0, math.min(1, fraction))
    local from = math.max(0, math.min(progress, startFraction or 0))
    local clippedStart = math.max(0, width) * from
    local clippedWidth = math.max(0, width) * progress
    if textures.owner == owner and textures.fullWidth == width and textures.height == height and textures.x == x
        and textures.y == y and textures.radius == radius and textures.fraction == progress
        and textures.startFraction == from then return end
    textures.width, textures.fullWidth, textures.fraction = clippedWidth, width, progress
    textures.startFraction = from
    textures.height, textures.x, textures.y, textures.radius = height, x, y, radius
    textures.owner = owner
    local capX, capY = math.min(radius, math.max(0, width) / 2), math.min(radius, math.max(0, height) / 2)
    local widths, heights = {capX, width - 2 * capX, capX}, {capY, height - 2 * capY, capY}
    local top = y
    for row = 1, 3 do
        local left = x
        for column = 1, 3 do
            local texture = textures[(row - 1) * 3 + column]
            local shownLeft = math.max(left - x, clippedStart)
            local shownRight = math.min(left - x + widths[column], clippedWidth)
            local shownWidth = math.max(0, shownRight - shownLeft)
            texture.barVisible = width > 0 and height > 0 and shownWidth > 0 and heights[row] > 0
            if not texture.barVisible then
                texture:Hide()
            else
                texture:ClearAllPoints()
                texture:SetPoint("TOPLEFT", owner, "TOPLEFT", x + shownLeft, top)
                local coordinates = textures.coordinates
                local u1, u2 = coordinates.u[column], coordinates.u[column + 1]
                local offset = (shownLeft - (left - x)) / widths[column]
                texture:SetTexCoord(u1 + (u2 - u1) * offset, u1 + (u2 - u1) * (offset + shownWidth / widths[column]),
                    coordinates.v[row], coordinates.v[row + 1])
                texture:SetWidth(shownWidth)
                texture:SetHeight(heights[row])
                texture:Show()
            end
            left = left + widths[column]
        end
        top = top - heights[row]
    end
end

function OwlStyle.TintBarArtwork(textures, r, g, b, alpha)
    for _, texture in ipairs(textures) do texture:SetVertexColor(r, g, b, alpha or 1) end
end

local numberSuffixes = {"k", "m", "b"}

function OwlStyle.FormatNumber(value)
    if type(value) ~= "number" or value ~= value or value < 0 or value == math.huge then
        return "—"
    end
    if value == 0 then return "0" end
    if value < 1000 then return tostring(math.floor(value)) end

    local suffixIndex = 1
    local tenth = 100
    local tenths = math.floor(value / tenth + 0.5)
    while tenths >= 10000 and suffixIndex < #numberSuffixes do
        suffixIndex = suffixIndex + 1
        tenth = tenth * 1000
        tenths = math.floor(value / tenth + 0.5)
    end

    local text = string.format("%.0f", math.floor(tenths / 10))
    local decimal = math.fmod(tenths, 10)
    if decimal ~= 0 then text = text .. "." .. decimal end
    return text .. numberSuffixes[suffixIndex]
end
