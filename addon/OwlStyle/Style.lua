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
colors.threatGauge = {
    [0] = colors.difficulty.trivial,
    [1] = colors.threat[1],
    [2] = colors.threat[2],
    [3] = colors.threat[3],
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
