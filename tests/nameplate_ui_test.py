import sys
from pathlib import Path
from lupa.lua51 import LuaRuntime
from addon_loader import load_test_addon

lua = LuaRuntime()
assert lua.eval("_VERSION") == "Lua 5.1"
lua.execute(r"""
function texture(path, alpha, blend)
    return {
        alpha = alpha, path = path,
        GetTexture = function(self) return self.path end,
        GetObjectType = function() return "Texture" end,
        GetBlendMode = function() return blend or "BLEND" end, GetVertexColor = function(self) return unpack(self.vertex or {1, 0, 0}) end,
        GetAlpha = function(self) return self.alpha end,
        SetAlpha = function(self, value) self.alpha = value end,
        SetAllPoints = function(self, frame) self.cover = frame end,
        SetPoint = function(self, ...) self.anchor = {...} end,
        SetWidth = function(self, value) self.width = value end,
        SetHeight = function(self, value) self.height = value end,
        SetVertexColor = function(self, ...) self.vertex = {...} end,
        GetTexCoord = function(self) return unpack(self.coords or {0.1, 0.2, 0.1, 0.8, 0.9, 0.2, 0.9, 0.8}) end,
        SetTexCoord = function(self, ...) self.coords = {...} end,
        SetBlendMode = function(self, mode) self.blend = mode end,
        IsShown = function(self) return self.visible == true end,
        Show = function(self) self.visible = true end,
        Hide = function(self) self.visible = false end,
        SetTexture = function(self, ...)
            if select("#", ...) == 1 and type((...)) == "string" then self.path = (...)
            else self.color = {...} end
        end,
    }
end

local function hookScript(self, event, handler)
    assert(not self[event], "duplicate " .. event .. " hook")
    self[event] = handler
end

function makePlate(color, isNameplate, borderInHealth, label)
    local border = texture(isNameplate and "Interface\\Tooltips\\Nameplate-Border" or "Other", 0.9)
    border:Show()
    local highlight = texture("Interface\\Tooltips\\Nameplate-Border", 0.75, "ADD")
    local name = {
        GetObjectType = function() return "FontString" end,
        GetText = function() return label end,
        IsShown = function(self) return self.visible ~= false end,
        top = 417, centerY = 411, alpha = 1,
        GetTop = function(self) return self.top end,
        GetCenter = function(self) return 300, self.centerY end,
        GetAlpha = function(self) return self.alpha end,
        SetAlpha = function(self, value) self.alpha = value end,
        Show = function(self) self.visible = true end,
        Hide = function(self) self.visible = false end,
    }
    local level = {
        alpha = 1, text = "80", visible = true,
        GetObjectType = function() return "FontString" end,
        GetText = function(self) return self.text end,
        GetAlpha = function(self) return self.alpha end,
        SetAlpha = function(self, value) self.alpha = value end,
        IsShown = function(self) return self.visible end,
        Show = function(self) self.visible = true end,
        Hide = function(self) self.visible = false end,
    }
    local threat = texture("Interface\\TargetingFrame\\UI-TargetingFrame-Flash", 1)
    local elite = texture("Interface\\Tooltips\\EliteNameplateIcon", 1)
    local boss = texture("Interface\\TargetingFrame\\UI-TargetingFrame-Skull", 1)
    local rare = texture("Interface\\Tooltips\\RareEliteNameplateIcon.blp", 1)
    local raid = texture("Interface\\TargetingFrame\\UI-RaidTargetingIcons", 1)
    elite:Show(); boss:Show(); rare:Show(); raid:Show()
    local health = {
        fill = texture("stock bar", 0.8),
        color = color,
        visible = true,
        hp = 63, bars = {}, HookScript = hookScript,
        width = 110, GetWidth = function(self) return self.width end,
        scale = 1, GetEffectiveScale = function(self) return self.scale end,
        GetObjectType = function() return "StatusBar" end,
        GetStatusBarTexture = function(self) return self.fill end,
        GetStatusBarColor = function(self) return unpack(self.color) end,
        GetMinMaxValues = function(self) return 0, self.maximum or 100 end,
        GetValue = function(self) return self.hp end,
        IsShown = function(self) return self.visible end,
        GetRegions = function() if borderInHealth then return border end end,
    }
    local cast = {
        alpha = 1, visible = false, minimum = 0, maximum = 1, value = 0, HookScript = hookScript,
        GetObjectType = function() return "StatusBar" end,
        GetAlpha = function(self) return self.alpha end,
        SetAlpha = function(self, value) self.alpha = value end,
        IsShown = function(self) return self.visible end,
        Show = function(self) self.visible = true end,
        Hide = function(self) self.visible = false end,
        GetMinMaxValues = function(self) return self.minimum, self.maximum end,
        GetValue = function(self) return self.value end,
        GetRegions = function(self) if self.spellLabel then return self.spellLabel end end,
    }
    local castBorder = texture("Interface\\Tooltips\\Nameplate-CastBar", 1)
    local castShield = texture("Interface\\Tooltips\\Nameplate-CastBar-Shield", 1)
    local castIcon = texture("Interface\\Icons\\Fireball", 1)
    local plate = {top = 410, scale = 1}
    name.GetParent = function() return plate end
    local object = {
        health = health, cast = cast, castBorder = castBorder, castShield = castShield, castIcon = castIcon,
        border = border, highlight = highlight, threat = threat, level = level, name = name, elite = elite, boss = boss, rare = rare, raid = raid, visible = true, alpha = 1, HookScript = hookScript,
        GetName = function() end, GetAlpha = function(self) return self.alpha end,
        GetObjectType = function() return "Frame" end,
        GetChildren = function() return health, cast end,
        GetRegions = function()
            return threat, not borderInHealth and border or nil, castBorder, castShield, castIcon, highlight, name, level, boss, raid, elite, rare
        end,
        IsShown = function(self) return self.visible end,
        GetTop = function(self) return self.top end,
        GetEffectiveScale = function(self) return self.scale end,
    }
    for key, value in pairs(object) do plate[key] = value end
    return plate
end

hostile = makePlate({1, 0, 0}, true, false, "Лесной паук")
friendly = makePlate({0, 1, 0}, true)
neutral = makePlate({1, 1, 0}, true, false, "Манекен")
unrelated = makePlate({1, 0, 0}, false)
children = {hostile, friendly, neutral, unrelated}
WorldFrame = {
    GetNumChildren = function() return #children end,
    GetChildren = function() return unpack(children) end,
}
SlashCmdList = {}
messages = {}
DEFAULT_CHAT_FRAME = {AddMessage = function(_, message) messages[#messages + 1] = message end}
UnitCanAttack = function(_, unit) return unit == "target" and targetAttackable or unit == "mouseover" and mouseoverAttackable end
UnitName = function(unit)
    if unit == "target" then return targetName end
    if unit == "mouseover" then return mouseoverName end
end
UnitReaction = function(unit)
    if unit == "target" then return targetReaction end
    if unit == "mouseover" then return mouseoverReaction end
end
UnitHealth = function(unit) return unit == "target" and targetHealth or unit == "mouseover" and mouseoverHealth end
UnitHealthMax = function(unit) return unit == "target" and targetMaxHealth or unit == "mouseover" and mouseoverMaxHealth end
clockTime = 100
unitGUIDs = {player = "PLAYER-GUID"}
unitDebuffs = {}
unitCasts, unitChannels = {}, {}
GetTime = function() return clockTime end
UnitGUID = function(unit) return unitGUIDs[unit] end
UnitDebuff = function(unit, index)
    local entry = (unitDebuffs[unit] or {})[index]
    if entry then return unpack(entry, 1, 11) end
end
GetSpellInfo = function(spellID)
    if spellInfo and spellInfo[spellID] then return unpack(spellInfo[spellID], 1, 7) end
    return "Spell" .. spellID, "", "Interface\\Icons\\Spell" .. spellID
end
UnitCastingInfo = function(unit)
    local cast = unitCasts[unit]
    if cast then return cast.name, "", cast.name, cast.icon, cast.startMS, cast.endMS, false, cast.id or 1, cast.protected or false end
end
UnitChannelInfo = function(unit)
    local cast = unitChannels[unit]
    if cast then return cast.name, "", cast.name, cast.icon, cast.startMS, cast.endMS, false, cast.protected or false end
end

function findLabel(bar, text)
    for _, label in ipairs(bar.labels or {}) do if label.text == text then return label end end
end

function findArrow(bar, side)
    local point = side == "left" and "RIGHT" or "LEFT"
    for _, frame in ipairs(bar.frames or {}) do
        if frame.anchor and frame.anchor[1] == point and frame.image
            and frame.image:GetTexture() == OwlStyle.media.unitFrameIcons then return frame end
    end
end

function hooksecurefunc(object, method, handler)
    local original = object[method]
    assert(original, "mock does not implement " .. method)
    object[method] = function(self, ...)
        original(self, ...)
        handler(self, ...)
    end
end

local function createFontString(self)
    local label = {
        SetFont = function(self, path, size, flags)
            if fontFailures and fontFailures[path] then return false end
            self.font = {path, size, flags}
            return true
        end,
        SetText = function(self, value) assert(self.font, "FontString:SetText(): Font not set") self.text = value end,
        SetTextColor = function(self, ...) self.color = {...} end,
        SetPoint = function(self, ...) self.anchor = {...} end,
        SetWidth = function(self, value) self.width = value end,
        SetHeight = function(self, value) self.height = value end,
        SetJustifyH = function(self, value) self.justifyH = value end,
        Show = function(self) self.visible = true end,
        Hide = function(self) self.visible = false end,
    }
    self.labels = self.labels or {}
    self.labels[#self.labels + 1] = label
    return label
end

function CreateFrame(kind, name, parent)
    if kind == "Frame" and parent then
        local glow = {
            SetPoint = function(self, point, target, relativePoint, x, y)
                self.anchor = {point, target, relativePoint, x, y}
                self.points = self.points or {}
                self.points[point] = {target, relativePoint, x, y}
            end,
            SetBackdrop = function(self, value)
                self.backdrop = value
                parent.glows = parent.glows or {}
                parent.glows[#parent.glows + 1] = self
            end,
            SetBackdropColor = function(self, ...) self.background = {...} end,
            SetWidth = function(self, value) self.width = value end,
            SetHeight = function(self, value) self.height = value end,
            CreateFontString = createFontString,
            CreateTexture = function(self)
                local image = texture("")
                self.image = image
                self.images = self.images or {}
                self.images[#self.images + 1] = image
                return image
            end,
            IsShown = function(self) return self.visible == true end,
            SetBackdropBorderColor = function(self, ...)
                self.color = {...}
                if self.color[1] < 0.2 then
                    parent.borderFrame = self
                    for i, edge in ipairs(parent.glows) do
                        if edge == self then table.remove(parent.glows, i) break end
                    end
                end
            end,
            Show = function(self) self.visible = true end,
            Hide = function(self) self.visible = false end,
        }
        parent.frames = parent.frames or {}
        parent.frames[#parent.frames + 1] = glow
        return glow
    end
    if kind == "Frame" then
        driver = {
            RegisterEvent = function(self, event)
                self.events = self.events or {}
                self.events[event] = true
            end,
            SetScript = function(self, event, handler) self[event] = handler end,
        }
        return driver
    end
    assert(kind == "StatusBar")
    local bar = {
        CreateFontString = createFontString,
        CreateTexture = function(self, _, layer)
            local layerTexture = texture("")
            if layer == "BACKGROUND" then
                self.track = layerTexture
            else
                self.overlay = layerTexture
            end
            return layerTexture
        end,
        SetAllPoints = function(self, frame) self.cover = frame end,
        GetTexCoord = function() return 0.1, 0.2, 0.1, 0.8, 0.9, 0.2, 0.9, 0.8 end,
        SetTexCoord = function(self, ...) self.coords = {...} end,
        SetBlendMode = function(self, mode) self.blend = mode end,
        IsShown = function(self) return self.visible == true end,
        Show = function(self) self.visible = true end,
        Hide = function(self) self.visible = false end,
        SetPoint = function(self, ...) self.anchor = {...} end,
        SetWidth = function(self, width) self.width = width end,
        GetWidth = function(self) return self.width end,
        GetEffectiveScale = function() return parent:GetEffectiveScale() end,
        SetHeight = function(self, height) self.height = height end,
        SetStatusBarTexture = function(self, path) self.fill = texture(path, 1) end,
        GetStatusBarTexture = function(self) return self.fill end,
        SetStatusBarColor = function(self, ...) self.color = {...} end,
        SetMinMaxValues = function(self, minValue, maxValue) self.minValue, self.maxValue = minValue, maxValue end,
        SetValue = function(self, value) self.value = value end,
        Show = function(self) self.visible = true end,
        Hide = function(self) self.visible = false end,
    }
    parent.bars = parent.bars or {}
    parent.bars[#parent.bars + 1] = bar
    return bar
end
""")
addon = Path(sys.argv[1]) if len(sys.argv) > 1 else None
load_test_addon(lua, addon)
lua.execute(r"""
assert(driver.OnUpdate)
driver:OnUpdate(0.016)
local style = hostile.health.bars[1]
assert(findLabel(style, "63%") and findLabel(style, "—"), "normalized native HP must show a percent, not a fabricated absolute HP")
assert(findLabel(style, "—").anchor[1] == "LEFT" and findLabel(style, "63%").anchor[1] == "RIGHT", "health and percent must occupy opposite ends")
assert(hostile.elite.alpha == 0 and hostile.boss.alpha == 0 and hostile.rare.alpha == 0, "native dragon, rare dragon or difficulty skull remains visible")
assert(hostile.raid.alpha == 1 and hostile.raid:IsShown(), "classification suppression must preserve raid marks")
for _, icon in ipairs({hostile.elite, hostile.boss}) do
    icon:SetAlpha(1)
    icon:SetTexCoord(0, 1, 0, 1)
    icon:Show()
end
driver:OnUpdate(0.001)
assert(hostile.elite.alpha == 0 and hostile.boss.alpha == 0 and hostile.elite.coords[2] == 0, "classification icons must stay blank between HP updates")
local plainFriendly = friendly.health.bars[1]
local plainNeutral = neutral.health.bars[1]
-- Target/hover changes can reset the native level between throttled HP ticks.
for _, name in ipairs({"Лесной паук", "Манекен", "Лесной паук"}) do
    targetName, targetAttackable = name, true
    for _, plate in ipairs({hostile, neutral}) do
        plate.level:SetAlpha(1)
        plate.level:Show()
        assert(plate.level.alpha == 0 and not plate.level:IsShown(), "target switch must not redraw native level before the next HP tick")
        -- Client writes need not pass through Lua hooks.
        plate.level.alpha, plate.level.visible = 1, true
    end
    driver:OnUpdate(0.001)
    assert(hostile.level.alpha == 0 and neutral.level.alpha == 0, "native level reset survived a frame between HP ticks")
    assert(not hostile.level:IsShown() and not neutral.level:IsShown(), "level text must stay disabled, not merely transparent")
end
targetName, targetAttackable = nil, false

local lateLevel = makePlate({1, 1, 0}, true, false, "Late level")
lateLevel.orderedRegions = true
lateLevel.level.text = ""
children[#children + 1] = lateLevel
driver:OnUpdate(0.016)
lateLevel.level.text = "80"
lateLevel.level:SetAlpha(1)
lateLevel.level:Show()
assert(lateLevel.level.alpha == 0 and not lateLevel.level:IsShown(), "a level initially empty during plate discovery must still be suppressed")
lateLevel.visible = false
lateLevel:OnHide()
lateLevel.level:SetAlpha(1)
lateLevel.level:Show()
assert(lateLevel.level.alpha == 0 and not lateLevel.level:IsShown(), "fading out must not restore level text")
lateLevel.health.color = {0, 1, 0}
lateLevel.visible = true
lateLevel:OnShow()
driver:OnUpdate(0.016)
assert(lateLevel.level.alpha == 1 and lateLevel.level:IsShown(), "friendly reuse must restore original native level visibility")
lateLevel.level:SetAlpha(0.8)
lateLevel.level:Show()
assert(lateLevel.level.alpha == 0.8 and lateLevel.level:IsShown(), "suppression hooks must stop acting after friendly restore")
lateLevel.health.color = {1, 0, 0}
lateLevel:OnShow()
driver:OnUpdate(0.016)
lateLevel.level:SetAlpha(1)
lateLevel.level:Show()
assert(lateLevel.level.alpha == 0 and not lateLevel.level:IsShown(), "enemy reuse must reenable level suppression")
assert(style and style.visible, "new hostile must be replaced on the first update, before 100 ms")
assert(style.height == 8 and style.anchor[2] == hostile and style.value == 63)
assert(hostile.name.alpha == 0 and neutral.name.alpha == 0, "plate names are still visible")
assert(not hostile.name:IsShown() and not neutral.name:IsShown(), "text must be disabled, not merely transparent")
for _, plate in ipairs({hostile, neutral}) do
    plate.name:Show()
    assert(not plate.name:IsShown(), "Show must not restore enemy names")
    plate.name.visible = true
    plate.name.alpha = 1
end
driver:OnUpdate(0.001)
assert(not hostile.name:IsShown() and hostile.name.alpha == 0)
assert(not neutral.name:IsShown() and neutral.name.alpha == 0)
assert(style.anchor[1] == "CENTER" and style.anchor[4] == 0 and style.anchor[5] == 10, "HP center must stay at the agreed position")
hostile.name.centerY = 423
hostile.health.scale = 0.5
driver:OnUpdate(0.2)
assert(style.anchor[5] == 35 and hostile.name.alpha == 0, "hidden name and differing UI scales must still position HP")
hostile.name.centerY = 411
hostile.health.scale = 1
driver:OnUpdate(0.2)
assert(hostile.level.alpha == 0, "enemy level is still drawn")
assert(hostile.threat.coords and hostile.threat.coords[1] == 0 and hostile.threat.coords[4] == 0, "native aggro art remains visible")
hostile.threat:Show()
driver:OnUpdate(0.2)
assert(style.glows and #style.glows >= 3 and style.glows[1].visible, "custom soft aggro glow is missing")
for _, edge in ipairs(style.glows) do
    assert(edge.points.TOPLEFT[1] == style and edge.points.BOTTOMRIGHT[1] == style)
end
hostile.threat.vertex = {1, 0.6, 0}
driver:OnUpdate(0.2)
assert(not style.glows[1].visible, "orange threat warning is being treated as full aggro")
hostile.threat:Hide()
driver:OnUpdate(0.2)
assert(not style.glows[1].visible)
assert(plainFriendly and plainFriendly.visible and plainFriendly.cover == friendly.health)
assert(plainFriendly.color[2] == 173/255 and plainFriendly.value == 63)
assert(plainFriendly.fill:GetTexture() == "stock bar" and plainFriendly.fill.alpha == 0.8)
assert(plainFriendly.overlay.cover == friendly.border and plainFriendly.overlay.alpha == 0.9)
assert(plainNeutral and plainNeutral.visible and plainNeutral.height == 8 and plainNeutral.anchor[2] == neutral,
    "yellow plates must use the agreed style before selecting any target")
assert(plainNeutral.borderFrame and neutral.level.alpha == 0)
assert(style.color[1] == 199/255 and style.color[2] == 64/255 and style.color[3] == 64/255)
assert(plainNeutral.color[1] == 217/255 and plainNeutral.color[2] == 196/255 and plainNeutral.color[3] == 92/255)
for _, plate in ipairs({hostile, friendly, neutral}) do
    assert(plate.health.fill.alpha == 0 and plate.border.alpha == 0, "native bar art must be suppressed")
end
assert(#unrelated.health.bars == 0 and unrelated.health.fill.alpha == 0.8)
hostile.highlight:Show()
hostile.health.hp = 29
driver:OnUpdate(0.2)
assert(style.overlay:IsShown() and style.overlay.cover == style and style.value == 29)
assert(style.overlay.color[4] == 0.30 and hostile.highlight.alpha == 0)
hostile.highlight:Hide()
driver:OnUpdate(0.2)
assert(not style.overlay:IsShown())

for _, withAggro in ipairs({false, true}) do
    hostile.highlight:Show()
    hostile.threat.visible = withAggro
    hostile.threat.vertex = {1, 0, 0}
    driver:OnUpdate(0.2)
    assert(style.overlay:IsShown())
    hostile.visible = false
    hostile:OnHide()
    assert(not style.visible and not style.overlay:IsShown())
    assert(hostile.highlight.alpha == 0, "OnHide restored the old hover graphic")
    assert(hostile.highlight.coords and hostile.highlight.coords[1] == 0, "native hover must remain blank while fading out")
    assert(hostile.level.alpha == 0 and hostile.name.alpha == 0 and hostile.threat.coords[1] == 0)
    hostile.health.visible = false
    hostile.health:OnHide()
    assert(hostile.highlight.alpha == 0, "health OnHide restored the old hover graphic")
    hostile.visible = true
    hostile.health.visible = true
    hostile.highlight.alpha = 0.75
    hostile:OnShow()
    hostile.health:OnShow()
    assert(hostile.highlight.alpha == 0, "native hover must already be hidden on reuse")
    driver:OnUpdate(0.016)
    assert(style.visible and style.overlay:IsShown() and style.overlay.alpha == 0.75)
    assert(style.glows[1].visible == withAggro)
end
hostile.highlight:Hide()
driver:OnUpdate(0.2)
assert(not style.overlay:IsShown())

hostile.visible = false
hostile:OnHide()
assert(not style.visible and hostile.health.fill.alpha == 0 and hostile.border.alpha == 0)
hostile.visible = true
hostile.health.color = {0, 1, 0}
hostile.health.fill.alpha = 0.8
hostile.border.alpha = 0.9
hostile:OnShow()
assert(hostile.health.fill.alpha == 0 and hostile.border.alpha == 0, "reused art must be suppressed on show")
driver:OnUpdate(0.016)
local recycled = hostile.health.bars[2]
assert(recycled.visible and recycled.color[2] == 173/255 and not style.visible)
assert(hostile.highlight.alpha == 0.75 and hostile.level.alpha == 1 and hostile.name.alpha == 1 and hostile.threat.coords[1] == 0.1)

local pending = makePlate({1, 0, 0}, true, true, "Large enemy")
pending.top = nil
children[#children + 1] = pending
driver:OnUpdate(0.016)
assert(pending.health.fill.alpha == 0 and pending.border.alpha == 0)
assert(not pending.health.bars[1].visible)
pending.top = 410
driver:OnUpdate(0.016)
assert(pending.health.bars[1].visible, "wait for missing geometry on the next frame")

local secondDummy = makePlate({1, 1, 0}, true, false, "Манекен")
children[#children + 1] = secondDummy
driver:OnUpdate(0.016)
assert(secondDummy.health.bars[1].visible and secondDummy.level.alpha == 0 and secondDummy.name.alpha == 0)
for _, hasTarget in ipairs({false, true, false}) do
    targetName = hasTarget and "Манекен" or nil
    targetAttackable = hasTarget
    driver:OnUpdate(0.2)
    assert(plainNeutral.visible and #neutral.health.bars == 1 and secondDummy.health.bars[1].visible)
end
neutral.highlight:Show()
driver:OnUpdate(0.2)
assert(plainNeutral.overlay:IsShown())
neutral.visible = false
neutral:OnHide()
assert(not plainNeutral.visible and neutral.highlight.alpha == 0 and neutral.level.alpha == 0)
neutral.visible = true
neutral:OnShow()
driver:OnUpdate(0.016)
assert(plainNeutral.visible and plainNeutral.overlay:IsShown())
neutral.health.color = {1, 0, 0}
driver:OnUpdate(0.2)
assert(plainNeutral.visible and #neutral.health.bars == 1)
assert(plainNeutral.color[1] == 199/255 and plainNeutral.color[2] == 64/255 and plainNeutral.color[3] == 64/255)
neutral.health.color = {0.5, 0.5, 0.5}
driver:OnUpdate(0.2)
assert(plainNeutral.visible and #neutral.health.bars == 1 and neutral.level.alpha == 0, "tapped enemy must keep the same layout")
assert(plainNeutral.color[1] == 0.5 and plainNeutral.color[2] == 0.5 and plainNeutral.color[3] == 0.5)
neutral.health.color = {0, 0, 1}
driver:OnUpdate(0.2)
assert(not plainNeutral.visible and neutral.health.bars[2].visible and neutral.level.alpha == 1)

local newTexture = texture("new stock", 0.7)
friendly.health.fill = newTexture
driver:OnUpdate(0.2)
assert(newTexture.alpha == 0 and plainFriendly.fill:GetTexture() == "new stock" and plainFriendly.fill.alpha == 0.7)
local first = makePlate({1, 0, 0}, true, false, "First")
local second = makePlate({1, 1, 0}, true, false, "Second")
children[#children + 1] = first
children[#children + 1] = second
targetName, targetAttackable, unitGUIDs.target = "First", true, "FIRST"
driver:OnUpdate(0.016)
local firstBar = first.health.bars[1]
local secondBar = second.health.bars[1]
local leftArrow, rightArrow = findArrow(firstBar, "left"), findArrow(firstBar, "right")
assert(leftArrow and rightArrow and leftArrow.visible and rightArrow.visible, "selected enemy needs both double-chevron icons")
assert(not findLabel(firstBar, ">") and not findLabel(firstBar, "<"), "selection must use artwork instead of font glyphs")
for _, arrow in ipairs({leftArrow, rightArrow}) do
    assert(arrow.width == 18 and arrow.height == 18)
    assert(arrow.anchor[2] == firstBar and math.abs(arrow.anchor[4]) == 6 and arrow.anchor[5] == 0)
    assert(#arrow.images == 2 and arrow.images[1].anchor[5] == -1, "selection artwork needs a downward shadow")
    assert(arrow.image.vertex[1] == 1 and arrow.image.vertex[2] == 1 and arrow.image.vertex[3] == 1)
    assert(arrow.images[1].vertex[1] == 27/255 and arrow.images[1].vertex[2] == 16/255 and arrow.images[1].vertex[3] == 19/255)
end
assert(leftArrow.image.coords[1] == .5 and leftArrow.image.coords[2] == .75)
assert(rightArrow.image.coords[1] == .75 and rightArrow.image.coords[2] == .5, "right arrow must point inward")
targetName, unitGUIDs.target = "Second", "SECOND"
driver:OnUpdate(0.001)
assert(not findArrow(firstBar, "left").visible and findArrow(secondBar, "left").visible)
targetAttackable, targetName = false, nil
driver:OnUpdate(0.001)
assert(not findArrow(secondBar, "left").visible)
targetAttackable, targetName = true, "Second"
second.visible = false
second:OnHide()
driver:OnUpdate(0.001)
assert(not findArrow(secondBar, "left").visible)
second.visible = true
second:OnShow()
driver:OnUpdate(0.016)
assert(findArrow(secondBar, "left").visible)
local duplicate = makePlate({1, 1, 0}, true, false, "Second")
children[#children + 1] = duplicate
driver:OnUpdate(0.016)
assert(not findArrow(secondBar, "left").visible, "ambiguous same-name targets must not get a guessed marker")
duplicate.alpha = 0.6
driver:OnUpdate(0.001)
assert(findArrow(secondBar, "left").visible)
local grayDummy = makePlate({0.2, 0.2, 0.2}, true, false, "Gray dummy")
local grayDummyCopy = makePlate({0.2, 0.2, 0.2}, true, false, "Gray dummy")
children[#children + 1] = grayDummy
children[#children + 1] = grayDummyCopy
targetName, targetReaction = "Gray dummy", 4
driver:OnUpdate(0.2)
for _, plate in ipairs({grayDummy, grayDummyCopy}) do
    local bar = plate.health.bars[1]
    assert(bar.visible and bar.color[1] == 217/255 and bar.color[2] == 196/255 and bar.color[3] == 92/255, "reaction 4 must yield yellow even with a dark source")
end
targetName, targetReaction = nil, nil
driver:OnUpdate(0.2)
assert(grayDummy.health.bars[1].color[2] == 196/255)
grayDummy.health.color = {1, 0, 0}
driver:OnUpdate(0.2)
assert(grayDummy.health.bars[1].color[2] == 64/255, "fresh hostile color must replace learned neutral reaction")
grayDummy.health.color = {0.2, 0.2, 0.2}
mouseoverName, mouseoverReaction = "Gray dummy", 5
driver:OnUpdate(0.2)
local friendlyDummy = grayDummy.health.bars[2]
assert(friendlyDummy.visible and friendlyDummy.color[1] == 74/255 and friendlyDummy.color[2] == 173/255 and friendlyDummy.color[3] == 74/255)

-- The native 0..100 bar is normalized. Match unit data to a visible target,
-- then immediately clear the absolute value when target identity changes.
local numeric = makePlate({1, 0, 0}, true, false, "Numeric target")
children[#children + 1] = numeric
targetName, targetAttackable, targetHealth, targetMaxHealth = "Numeric target", true, 14600, 20000
unitGUIDs.target = "NUMERIC"
numeric.health.hp = 73
driver:OnUpdate(0.2)
local numericBar = numeric.health.bars[1]
assert(findLabel(numericBar, "14.6k") and findLabel(numericBar, "73%"), "selected target absolute health was not formatted")
targetHealth = 1000000
targetMaxHealth = 2000000
numeric.health.hp = 50
driver:OnUpdate(0.2)
assert(findLabel(numericBar, "1m") and findLabel(numericBar, "50%"), "million health formatting or live percent update")
targetHealth, targetMaxHealth = 999, 2000
driver:OnUpdate(0.2)
assert(findLabel(numericBar, "999"), "small health must not acquire a thousands suffix")
targetName, targetAttackable = nil, false
driver:OnUpdate(0.001)
assert(findLabel(numericBar, "—"), "old target health leaked after target clear")
numeric.health.maximum, numeric.health.hp = 20000, 3600
driver:OnUpdate(0.2)
assert(findLabel(numericBar, "3.6k") and findLabel(numericBar, "18%"), "native absolute range must be used when available")
numeric.health.maximum = 0
driver:OnUpdate(0.2)
assert(findLabel(numericBar, "—"), "unready health range must not divide by zero or reuse stale data")
numeric.health.maximum, numeric.health.hp = 100, 500
driver:OnUpdate(0.2)
assert(findLabel(numericBar, "100%"), "over-range health must be clamped")
numeric.health.hp = -10
driver:OnUpdate(0.2)
assert(findLabel(numericBar, "0%"), "negative health must be clamped")
numeric.health.hp = 73
numeric.highlight:Show()
mouseoverName, mouseoverAttackable, mouseoverHealth, mouseoverMaxHealth = "Numeric target", true, 14600, 20000
unitGUIDs.mouseover = "NUMERIC"
driver:OnUpdate(0.2)
assert(findLabel(numericBar, "14.6k"), "a uniquely highlighted mouseover should supply absolute health")
numeric.highlight:Hide()
mouseoverName, mouseoverAttackable = nil, false
local sameName = makePlate({1, 0, 0}, true, false, "Numeric target")
children[#children + 1] = sameName
targetName, targetAttackable, targetHealth, targetMaxHealth = "Numeric target", true, 14600, 20000
driver:OnUpdate(0.2)
assert(findLabel(numericBar, "—") and findLabel(sameName.health.bars[1], "—"), "ambiguous same-name targets must not inherit each other's absolute health")
sameName.alpha = 0.6
driver:OnUpdate(0.001)
assert(findLabel(numericBar, "14.6k"), "absolute health must recover once target matching becomes unambiguous")
numeric.visible = false
numeric:OnHide()
assert(numeric.elite.alpha == 0 and numeric.boss.alpha == 0, "fading out restored native classification")
numeric.health.color = {0, 1, 0}
numeric.visible = true
numeric:OnShow()
driver:OnUpdate(0.2)
assert(numeric.elite.alpha == 1 and numeric.boss.alpha == 1 and not numericBar.visible, "friendly reuse must restore native classification and hide health labels with the custom bar")

-- A failed font load must not let SetText execute without a usable font.
fontFailures = {[OwlStyle.media.healthFont] = true}
local fallbackPlate = makePlate({1, 0, 0}, true, false, "Font fallback")
children[#children + 1] = fallbackPlate
driver:OnUpdate(0.2)
local fallbackLabel = findLabel(fallbackPlate.health.bars[1], "63%")
assert(fallbackLabel.font[1] == "Fonts\\FRIZQT__.TTF", "an unavailable custom font must use the built-in game font without another addon")
""")
print("PASS: Lua 5.1; native level resets and empty initial text; split HP/percent, missing and unit health data, classification suppression and friendly restore; appearance, arrows, reaction, hover, aggro and lifecycle regressions.")
