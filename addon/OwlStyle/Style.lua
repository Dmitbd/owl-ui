-- Shared style data only. Game state and frame lifecycle belong to each addon.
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
        healthFont = "Interface\\AddOns\\OwlStyle\\Media\\Fonts\\PTSansNarrow.ttf",
        fallbackHealthFont = "Interface\\AddOns\\DBM-Core\\Fonts\\PTSansNarrow.ttf",
        white = "Interface\\Buttons\\WHITE8X8",
        statusBar = "Interface\\TargetingFrame\\UI-StatusBar",
        border = "interface\\tooltips\\nameplate-border",
    },
}
