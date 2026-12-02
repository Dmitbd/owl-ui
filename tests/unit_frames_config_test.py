"""Exercise the WoW 3.3.5a addon-load and slash-command entry points on Lua 5.1."""
from lupa.lua51 import LuaRuntime
from addon_loader import load_test_addon


def new_session():
    lua = LuaRuntime()
    assert lua.eval("_VERSION") == "Lua 5.1"
    lua.execute(r"""
local frames, watches, visibilityDrivers = {}, {}, {}
local methods = {}
local function protected(frame)
    if frame.template == "SecureUnitButtonTemplate" or visibilityDrivers[frame] then
        assert(not combat, "addon modified a protected frame during combat")
    end
end
function methods:RegisterEvent(event) self.events[event] = true end
function methods:UnregisterEvent(event) self.events[event] = nil end
function methods:SetScript(script, handler) self[script] = handler end
function methods:HookScript(script, handler) self[script] = handler end
function methods:SetAttribute(key, value) protected(self); self.attrs[key] = value end
function methods:GetAttribute(key) return self.attrs[key] end
function methods:EnableMouse(enabled) protected(self); self.mouse = enabled end
function methods:RegisterForClicks(...) protected(self); self.clicks = {...} end
function methods:GetParent() return self.parent end
function methods:SetParent(parent) protected(self); self.parent = parent end
function methods:SetWidth(width) protected(self); self.width = width end
function methods:SetHeight(height) protected(self); self.height = height end
function methods:GetWidth() return self.width end
function methods:GetHeight() return self.height end
function methods:SetFrameLevel(level) protected(self); self.frameLevel = level end
function methods:GetFrameLevel() return self.frameLevel end
function methods:SetPoint(...) protected(self); self.points[#self.points+1] = {...} end
function methods:GetPoint(index)
    local point = self.points[index or 1]
    if point then return unpack(point) end
end
function methods:GetNumPoints() return #self.points end
function methods:ClearAllPoints() protected(self); self.points = {} end
function methods:SetAllPoints(relative) self.allPoints = relative end
function methods:IsVisible()
    return self.shown and (not self.parent or self.parent:IsVisible())
end
function methods:Show() protected(self); self.shown = true end
function methods:Hide() protected(self); self.shown = false end
function methods:SetTexture(texture) self.texture = texture end
function methods:SetTexCoord(...) self.texCoord = {...} end
function methods:SetVertexColor(...) self.color = {...} end
function methods:SetStatusBarTexture(texture) self.texture = texture end
function methods:SetStatusBarColor(...) self.color = {...} end
function methods:SetMinMaxValues(minimum, maximum) self.maximum = maximum end
function methods:SetValue(value)
    assert(value == value and value >= 0 and value <= self.maximum)
    self.value = value
end
function methods:SetFont(...) self.font = {...}; return true end
function methods:SetTextColor(...) self.color = {...} end
function methods:SetText(text) self.text = text or "" end
function methods:GetText() return self.text end
function methods:GetStringWidth()
    local width = 0
    local visible = (self.text or ""):gsub("|cff%x%x%x%x%x%x", ""):gsub("|r", "")
    for char in visible:gmatch("[^\128-\191][\128-\191]*") do
        local lead = char:byte()
        assert(#char == (lead < 128 and 1 or lead < 224 and 2 or lead < 240 and 3 or 4),
            "an incomplete UTF-8 character reached the font")
        local glyphWidth = char == "Ш" and 11 or char == "." and 3 or char == "i" and 3 or 7
        width = width + glyphWidth * self.font[2] / 14
    end
    return width * (fontWidthScale or 1)
end
local function object(kind, parent, template)
    return setmetatable({
        kind = kind, parent = parent, template = template, shown = true, mouse = kind == "Button",
        frameLevel = parent and parent:GetFrameLevel() + 1 or 0,
        events = {}, attrs = {}, points = {}, children = {}, regions = {},
    }, {__index = methods})
end
function methods:CreateFontString()
    local region = object("FontString", self)
    self.regions[#self.regions+1] = region
    return region
end
function methods:CreateTexture(name, layer)
    local region = object("Texture", self)
    region.layer = layer
    self.regions[#self.regions+1] = region
    return region
end
function CreateFrame(kind, name, parent, template)
    local frame = object(kind, parent, template)
    protected(frame)
    frames[#frames+1] = frame
    if parent then parent.children[#parent.children+1] = frame end
    return frame
end

UIParent = object("Frame")
UIParent.height = 800
PlayerFrame = object("Button", UIParent, "SecureUnitButtonTemplate")
TargetFrame = object("Button", UIParent, "SecureUnitButtonTemplate")
PetFrame = object("Button", PlayerFrame, "SecureUnitButtonTemplate")
PetFrame:SetPoint("TOPLEFT", PlayerFrame, "TOPLEFT", 80, -60)
FocusFrame = object("Button", UIParent, "SecureUnitButtonTemplate")
PartyMemberFrame1 = object("Button", UIParent, "SecureUnitButtonTemplate")
TargetFrameDropDown = object("Frame", TargetFrame, "UIDropDownMenuTemplate")
PlayerFrameDropDown = object("Frame", PlayerFrame, "UIDropDownMenuTemplate")
function InCombatLockdown() return combat end

units = {player = {hp = 24350, max = 30000, class = "DRUID", reaction = 5, name = "ПроверочнаяСова",
    realm = "Circle", level = 80}}
group, flags = {}, {}
function UnitExists(unit) return units[unit] ~= nil end
function UnitIsPlayer(unit) return units[unit].class ~= nil end
function UnitIsConnected(unit) return not units[unit].offline end
function UnitIsGhost(unit) return units[unit].ghost end
function UnitIsDead(unit) return units[unit].dead end
function UnitHealth(unit) return units[unit].hp end
function UnitHealthMax(unit) return units[unit].max end
function UnitClass(unit) return "class name", units[unit].class end
function UnitReaction(unit, reference) return units[unit].reaction end
function UnitIsUnit(a, b) return units[a] and units[a] == units[b] end
function UnitName(unit) return units[unit].name, units[unit].realm end
function UnitLevel(unit) return units[unit].level or -1 end
function UnitCanAttack(_, unit) return units[unit].reaction <= 4 end
function UnitAffectingCombat(unit) return combat end
function IsResting() return flags.resting end
function UnitIsAFK(unit) return flags.afk end
function UnitIsDND(unit) return flags.dnd end
function GetNumRaidMembers() return group.raid or 0 end
function GetNumPartyMembers() return group.party or 0 end
function IsRaidLeader() return group.raidLeader end
function IsRaidOfficer() return group.raidOfficer end
function IsPartyLeader() return group.partyLeader end
function GetLootMethod() return group.lootMethod, group.partyMaster, group.raidMaster end
function GetPartyAssignment(assignment, unit) return group[assignment] end
function UnitGroupRolesAssigned(unit) return group.tank, group.healer, group.damage end
function UnitDetailedThreatSituation(playerUnit, targetUnit)
    assert(playerUnit == "player" and targetUnit == "target")
    threatQueries = (threatQueries or 0) + 1
    local t = units.target.threat
    if t then return t.tanking, t.status, t.scaled, t.raw end
end
QuestDifficultyColors = {
    impossible = {r = 1, g = 0.1, b = 0.1},
    verydifficult = {r = 1, g = 0.5, b = 0.25},
    difficult = {r = 1, g = 1, b = 0},
    standard = {r = 0.25, g = 0.75, b = 0.25},
    trivial = {r = 0.5, g = 0.5, b = 0.5},
}
function GetQuestDifficultyColor(level)
    local delta = level - UnitLevel("player")
    local native = QuestDifficultyColors[delta >= 5 and "impossible" or delta >= 3 and "verydifficult"
        or delta >= -2 and "difficult" or delta >= -9 and "standard" or "trivial"]
    return {r = native.r, g = native.g, b = native.b}
end

function SecureUnitButton_OnLoad(frame, unit, menu)
    frame:SetAttribute("unit", unit)
    frame:SetAttribute("*type1", "target")
    frame:SetAttribute("*type2", "menu")
    frame.menu = menu
end
function RegisterUnitWatch(frame)
    protected(frame)
    watches[frame] = true
    frame.shown = UnitExists(frame:GetAttribute("unit"))
end
function UnregisterUnitWatch(frame) protected(frame); watches[frame] = nil end
local function updateVisibility(frame, rule)
    local whenMounted, otherwise = rule:match("^%[vehicleui%]%s*(%a+)%s*;%s*(%a+)$")
    assert(whenMounted and otherwise, "unsupported visibility condition")
    frame.shown = (vehicleUI and whenMounted or otherwise) == "show"
end
function RegisterStateDriver(frame, state, rule)
    assert(not combat and state == "visibility")
    visibilityDrivers[frame] = rule
    updateVisibility(frame, rule)
end
function setVehicleUI(active)
    vehicleUI = active
    -- Wrath's PlayerFrame_ToVehicleArt / ToPlayerArt swap both native units.
    PlayerFrame.unit, PetFrame.unit = active and "vehicle" or "player", active and "player" or "pet"
    PlayerFrame.attrs.unit, PetFrame.attrs.unit = PlayerFrame.unit, PetFrame.unit
    units.vehicle = active and {hp = 87000, max = 90000} or nil
    for frame, rule in pairs(visibilityDrivers) do updateVisibility(frame, rule) end
end
function UIDropDownMenu_Initialize(menu, initialize, displayMode) menu.initialize = initialize end
function UnitPopup_ShowMenu(menu, _, unit)
    menu.unit = unit
    openMenuUnit = unit
end
function TargetFrameDropDown_Initialize(menu) UnitPopup_ShowMenu(menu, "TARGET", "target") end
TargetFrameDropDown.initialize = TargetFrameDropDown_Initialize
PlayerFrameDropDown.initialize = function(menu)
    if PlayerFrame.unit == "vehicle" then UnitPopup_ShowMenu(menu, "VEHICLE", "vehicle")
    else UnitPopup_ShowMenu(menu, "SELF", "player") end
end

DropDownList1 = object("Button", UIParent)
DropDownList1:Hide()
UnitPopupFrames = {"PlayerFrameDropDown", "TargetFrameDropDown"}
local actionDistance = {TRADE = 2, INSPECT = 1}
function ToggleDropDownMenu(_, _, menu, anchor)
    UIDROPDOWNMENU_OPEN_MENU = menu
    menu.initialize(menu)
    DropDownList1.anchor = anchor
    DropDownList1.enabled = {TRADE = true, INSPECT = true}
    DropDownList1:Show()
end
-- Model the Wrath SecureUnitButton right-click path, including a delegated click.
SecureUnitButton_OnLoad(PlayerFrame, "player", function()
    ToggleDropDownMenu(1, nil, PlayerFrameDropDown, "PlayerFrame", 106, 27)
end)
SecureUnitButton_OnLoad(TargetFrame, "target", function()
    ToggleDropDownMenu(1, nil, TargetFrameDropDown, "TargetFrame", 120, 10)
end)
function methods:Click(button)
    assert(button == "RightButton")
    local action = self:GetAttribute("*type2")
    if action == "menu" and spellTargeting then spellTargeting = false; return end
    if not UnitExists(self:GetAttribute("unit")) then return end
    if action == "click" then
        self:GetAttribute("*clickbutton2"):Click(button)
    elseif action == "menu" then
        self:menu(self:GetAttribute("unit"), button)
    end
end
function rightClick(frame)
    assert(frame:IsVisible() and frame.mouse, "a hardware click requires a visible, mouse-enabled frame")
    frame:Click("RightButton")
end
function UnitPopup_OnUpdate()
    if not DropDownList1:IsVisible() then return end
    -- Wrath only runs distance checks for popups known to UnitPopupFrames.
    for _, name in ipairs(UnitPopupFrames) do
        local menu = _G[name]
        if UIDROPDOWNMENU_OPEN_MENU == menu then
            for action, distance in pairs(actionDistance) do
                DropDownList1.enabled[action] = units[menu.unit].range[distance]
            end
            return
        end
    end
end
GameTooltip = {IsOwned = function(self, owner) return self.owner == owner end}
function GameTooltip:Hide() self.owner = nil; self.unit = nil end
function UnitFrame_OnEnter(frame) GameTooltip.owner = frame; GameTooltip.unit = frame.unit end
function UnitFrame_OnLeave() GameTooltip:Hide() end

function panel(unit)
    for _, frame in ipairs(frames) do
        if frame.template == "SecureUnitButtonTemplate" and frame:GetAttribute("unit") == unit then
            return frame
        end
    end
end
function created_frame_count() return #frames end
function healthbar(unit)
    for _, child in ipairs(panel(unit).children) do
        if child.kind == "StatusBar" then return child end
    end
end
function label(unit, point, relativePoint)
    local button = panel(unit)
    for _, parent in ipairs({button, unpack(button.children)}) do
        for _, region in ipairs(parent.regions) do
            if region.kind == "FontString" then
                local anchor, reference, relativeAnchor = region:GetPoint()
                if anchor == point and reference == button and (not relativePoint or relativeAnchor == relativePoint) then
                    return region
                end
            end
        end
    end
end
function check_threat_layout(expectedLeft, expectedRight)
    local target = panel("target")
    local bar, amount, level = target.threat, target.amount, target.level
    local anchor, reference, relativeAnchor, x, y = bar:GetPoint()
    local edge = x + (relativeAnchor == "BOTTOMRIGHT" and target:GetWidth() or 0)
    local left = edge - (anchor == "TOPRIGHT" and bar:GetWidth() or 0)
    local right = left + bar:GetWidth()
    assert(math.abs(right - expectedRight) < 0.0001,
        string.format("a full threat bar must stop 14 units before the level: expected %g, got %g", expectedRight, right))
    assert(math.abs(left - expectedLeft) < 0.0001,
        string.format("the threat bar must begin at the intended position: expected %g, got %g (%s)",
            expectedLeft, left, amount.text))
    assert(bar:IsVisible() and reference == target and y == 5 and bar:GetHeight() == 10,
        "the threat bar must straddle the lower HP edge")
    assert(select(4, amount:GetPoint()) == 6 and select(4, level:GetPoint()) == -6,
        "HP and level must keep their original anchors")
    local textAnchor, textReference, textRelative, x, textY = bar.text:GetPoint()
    assert(textAnchor == "LEFT" and textReference == bar and textRelative == "LEFT" and x == -4 and textY == 0,
        "the first digit must start four units before the bar")
    assert(left + x >= 6 + amount:GetStringWidth() + 6 - 0.0001, "the threat number must clear the HP amount")
    if bar.text:IsVisible() then
        local fullPercentWidth = 4 * 7 * bar.text.font[2] / 14 * (fontWidthScale or 1)
        assert(x + fullPercentWidth + 1 <= bar:GetWidth() + 0.0001, "100% must clear the right border")
    end
end
local function close(a, b) return math.abs(a - b) < 0.0001 end
local function check_bar_patches(layer, x, y, width, height, corner, u, v)
    local bar = panel("target").threat
    local cap = math.min(corner, width / 2)
    local widths, heights = {cap, width - cap * 2, cap}, {corner, height - corner * 2, corner}
    local count = 0
    for _, patch in ipairs(bar.regions) do
        if patch.layer == layer then
            local col, row = count % 3 + 1, math.floor(count / 3) + 1
            count = count + 1
            assert(patch.kind == "Texture"
                and patch.texture == "Interface\\AddOns\\OwlStyle\\Media\\Textures\\UnitFrameBar.tga",
                "threat artwork must use the shared alpha atlas")
            local u1, u2, v1, v2 = unpack(patch.texCoord)
            assert(u1 == u[col]/128 and u2 == u[col + 1]/128 and v1 == v[row]/128 and v2 == v[row + 1]/128,
                "threat patch must sample the matching part of the atlas")
            if widths[col] <= 0 then
                assert(not patch:IsVisible(), "zero-width patches must be hidden")
            else
                local point, parent, relativePoint, dx, dy = patch:GetPoint()
                local xOffsets, yOffsets = {0, cap, width - cap}, {0, corner, height - corner}
                assert(patch:IsVisible() and point == "TOPLEFT" and parent == bar and relativePoint == "TOPLEFT")
                assert(close(patch.width, widths[col]) and close(patch.height, heights[row])
                    and close(dx, x + xOffsets[col]) and close(dy, y - yOffsets[row]),
                    "threat patch must preserve its corner or join its neighboring patch")
            end
        end
    end
    assert(count == 9, "each threat layer needs nine reusable atlas patches")
end
function check_threat_artwork(fraction, glow)
    local bar = panel("target").threat
    local width = bar:GetWidth()
    local roundedU, roundedV = {112, 116, 124, 128}, {0, 4, 12, 16}
    local glowUV = {0, 32, 64, 96}
    check_bar_patches("BORDER", 0, 0, width, 10, 2, roundedU, roundedV)
    check_bar_patches("ARTWORK", 1, -1, (width - 2) * fraction, 8, 1, roundedU, roundedV)
    check_bar_patches("BACKGROUND", -6, 6, glow and width + 12 or 0, 22, 8, glowUV, glowUV)
end
function check_threat_glow_hidden()
    for _, patch in ipairs(panel("target").threat.regions) do
        if patch.layer == "BACKGROUND" then assert(not patch:IsVisible(), "inactive glow must be hidden") end
    end
end
function check_threat_color(r, g, b, glow)
    for _, patch in ipairs(panel("target").threat.regions) do
        if patch.layer == "ARTWORK" or patch.layer == "BORDER" or (patch.layer == "BACKGROUND" and glow) then
            local color = patch.color
            local red, green, blue = r, g, b
            if patch.layer == "BORDER" then red, green, blue = 27, 16, 19 end
            assert(color[1] == red/255 and color[2] == green/255 and color[3] == blue/255,
                "unexpected threat artwork tint")
        end
    end
end
function resize(height)
    UIParent.height = height
    if UIParent.OnSizeChanged then UIParent:OnSizeChanged(1200, height) end
end
function advance_time(elapsed)
    for _, frame in ipairs(frames) do
        if frame.OnUpdate and frame:IsVisible() then frame:OnUpdate(elapsed) end
    end
end
function dispatch(event, ...)
    if event == "PLAYER_TARGET_CHANGED" then
        for frame in pairs(watches) do frame.shown = UnitExists(frame:GetAttribute("unit")) end
        TargetFrame.shown = UnitExists("target")
    end
    for _, frame in ipairs(frames) do
        if frame.events[event] then frame:OnEvent(event, ...) end
    end
end

SlashCmdList = {}
local messages = {}
function print(message) messages[#messages + 1] = message end
function run_slash(message)
    messages = {}
    for key, handler in pairs(SlashCmdList) do
        if _G["SLASH_" .. key .. "1"] == "/owlframes" then
            handler(message)
            return table.concat(messages, "\n")
        end
    end
    error("/owlframes is not registered")
end
""")
    load_test_addon(lua, name="OwlUnitFrames")
    return lua


def finish_loading(lua):
    lua.globals().dispatch("ADDON_LOADED", "OwlUnitFrames")
    lua.globals().dispatch("PLAYER_ENTERING_WORLD")


def check_status(message, enabled):
    expected_mode = "включён" if enabled else "выключен"
    assert f"режим настройки {expected_mode}" in message, message


lua = new_session()
game = lua.globals()
assert game.OwlUnitFramesDB is None, "settings accessed before the client loads SavedVariables"
game.dispatch("ADDON_LOADED", "OwlNameplates")
assert game.OwlUnitFramesDB is None, "settings initialized for a different addon"
finish_loading(lua)
lua.execute(r"""
local player, target = panel("player"), panel("target")
assert(player and target, "entering the world must create the player and target HP panels")
assert(player:IsVisible() and not target:IsVisible(), "only player is visible without a target")
for index, button in ipairs({player, target}) do
    local point, parent, relativePoint, x, y = button:GetPoint()
    assert(point == "CENTER" and parent == UIParent and relativePoint == "BOTTOM")
    assert(button.width == 280 and button.height == 30 and x == (index == 1 and -300 or 300) and y == 200,
        "large HP panels must be 280 by 30 with centers at -300 and +300")
    assert(button.attrs["*type1"] == "target")
    assert(button.attrs["*type2"] == "click" and button.attrs["*clickbutton2"] == (index == 1 and PlayerFrame or TargetFrame),
        "right click must delegate to the stock unit button")
    assert(button.clicks[1] == "LeftButtonUp" and button.clicks[2] == "RightButtonUp")
    local track = button.regions[1]
    assert(track.allPoints == button and track.texture == OwlStyle.media.white)
    for channel = 1, 3 do
        assert(track.color[channel] == OwlStyle.colors.track[channel])
    end
    local bar = healthbar(button.attrs.unit)
    local first, _, _, left, top = bar:GetPoint(1)
    local second, _, _, right, bottom = bar:GetPoint(2)
    assert(first == "TOPLEFT" and left == 1 and top == -1)
    assert(second == "BOTTOMRIGHT" and right == -1 and bottom == 1)
end
assert(not PlayerFrame:IsVisible() and not TargetFrame:IsVisible(), "stock panels replaced")
local point, relative, relativePoint, x, y = PetFrame:GetPoint()
assert(PetFrame:IsVisible() and PetFrame:GetParent() == UIParent and relative == PlayerFrame
    and point == "TOPLEFT" and relativePoint == "TOPLEFT" and x == 80 and y == -60, "stock pet keeps its placement")
assert(FocusFrame:IsVisible() and PartyMemberFrame1:IsVisible())
local percent = label("player", "RIGHT", "TOPRIGHT")
local health = label("player", "RIGHT", "BOTTOMRIGHT")
assert(percent and health, "player HP needs distinct labels on the top-right and bottom-right edges")
for _, text in ipairs({percent, health}) do
    local _, relative, _, x, y = text:GetPoint()
    assert(relative == player and x == -6 and y == 0)
    assert(text.font[1] == OwlStyle.media.healthFont and text.font[3] == "OUTLINE")
    assert(text.color[1] == 1 and text.color[2] == 1 and text.color[3] == 1)
end
assert(percent.text == "81%" and percent.font[2] == 20)
assert(health.text == "24.4к / 30к" and health.font[2] == 14)
assert(label("player", "CENTER").text == "")
local targetPercent = label("target", "LEFT", "TOPLEFT")
local targetHealth = label("target", "LEFT", "BOTTOMLEFT")
assert(targetPercent and targetHealth, "target HP needs distinct labels on the top-left and bottom-left edges")
for _, text in ipairs({targetPercent, targetHealth}) do
    local _, relative, _, x, y = text:GetPoint()
    assert(relative == target and x == 6 and y == 0)
    assert(text.font[1] == OwlStyle.media.healthFont and text.font[3] == "OUTLINE")
    assert(text.color[1] == 1 and text.color[2] == 1 and text.color[3] == 1)
end
assert(targetPercent.font[2] == 20 and targetHealth.font[2] == 14)
local playerName = label("player", "BOTTOMLEFT", "TOPLEFT")
assert(playerName and playerName.text == "ПроверочнаяСова", "the player needs a full name above its HP bar")
local _, _, _, x, y = playerName:GetPoint()
assert(x == 6 and y == 3 and playerName.font[2] == 14)
assert(label("player", "LEFT", "BOTTOMLEFT").text == "lv 80")
resize(1000)
local _, _, _, _, y = player:GetPoint()
assert(y == 250, "the vertical anchor follows UIParent height")
UIParent.height = 960
dispatch("CVAR_UPDATE", "UISCALE")
assert(select(5, player:GetPoint()) == 240)
dispatch("PLAYER_ENTERING_WORLD")
assert(panel("player") == player and panel("target") == target and PetFrame:IsVisible())
""")
status = game.run_slash("")
check_status(status, False)
for command in ("/owlframes config", "/owlframes config on", "/owlframes config off"):
    assert command in status, status

check_status(game.run_slash("config"), True)
lua.execute(r"""
assert(panel("target"):IsVisible() and not panel("player").mouse and not panel("target").mouse)
local percent, health = label("player", "RIGHT", "TOPRIGHT"), label("player", "RIGHT", "BOTTOMRIGHT")
assert(percent.text == "81%" and health.text == "24.4к / 30к")
assert(label("target", "LEFT", "BOTTOMLEFT").text == "186.4к / 255.3к"
    and label("target", "LEFT", "TOPLEFT").text == "73%")
assert(label("player", "BOTTOMLEFT", "TOPLEFT").text == "Сова")
local target = panel("target")
assert(target.name.text ~= "" and target.ellipsis:IsVisible())
assert(target.threat.text:IsVisible() and target.threat.text.text == "67%")
check_threat_layout(154, 220)
assert(target.threat.text.font[2] == 18 and target.threat.text.font[2] > target.threat:GetHeight())
check_threat_artwork(.67, false)
check_threat_color(27, 16, 19)
fontWidthScale = 1.2
dispatch("CVAR_UPDATE", "UISCALE")
check_threat_layout(154, 212)
check_threat_artwork(.67, false)
fontWidthScale = 1
dispatch("CVAR_UPDATE", "UISCALE")
check_threat_layout(154, 220)
check_threat_artwork(.67, false)
for _, key in ipairs({"leader", "loot", "damage", "combat"}) do
    assert(panel("player").icons[key]:IsVisible(), "preview icon missing: " .. key)
end
assert(healthbar("player").color[1] == OwlStyle.colors.class.DRUID[1])
assert(healthbar("target").color[1] == OwlStyle.colors.reaction.hostile[1])
units.player.hp = 15000
dispatch("UNIT_HEALTH", "player")
assert(percent.text == "81%" and health.text == "24.4к / 30к", "preview does not consume live health")
""")
check_status(game.run_slash("config"), False)
lua.execute(r"""
assert(not panel("target"):IsVisible() and panel("player").mouse)
assert(panel("target").name.text == "" and not panel("target").threat:IsVisible())
assert(not panel("player").icons.leader:IsVisible() and not panel("player").icons.damage:IsVisible())
local percent, health = label("player", "RIGHT", "TOPRIGHT"), label("player", "RIGHT", "BOTTOMRIGHT")
local status = label("player", "CENTER")
assert(percent.text == "50%" and health.text == "15к / 30к")
units.player.hp, units.player.max = 11500, 25000
dispatch("UNIT_MAXHEALTH", "player")
assert(percent.text == "46%" and health.text == "11.5к / 25к")
units.player.max = 0
dispatch("UNIT_MAXHEALTH", "player")
assert(percent.text == "—" and health.text == "11.5к / —" and healthbar("player").value == 0)
units.player.max = nil
dispatch("UNIT_MAXHEALTH", "player")
assert(percent.text == "—" and health.text == "11.5к / —")
units.player.max = 25000
dispatch("UNIT_MAXHEALTH", "player")
assert(percent.text == "46%" and health.text == "11.5к / 25к")
units.player.dead = true
dispatch("PLAYER_DEAD")
assert(status.text == "Мёртв" and percent.text == "" and health.text == "")
units.player.dead, units.player.ghost = false, true
dispatch("PLAYER_ALIVE")
assert(status.text == "Призрак" and percent.text == "" and health.text == "")
units.player.ghost = false
dispatch("PLAYER_UNGHOST")
assert(status.text == "" and percent.text == "46%" and health.text == "11.5к / 25к")
units.player.offline = true
dispatch("UNIT_HEALTH", "player")
assert(status.text == "Не в сети" and percent.text == "" and health.text == "")
units.player.offline = false
dispatch("UNIT_HEALTH", "player")
assert(status.text == "" and percent.text == "46%" and health.text == "11.5к / 25к")
""")
check_status(game.run_slash("  CONFIG   ON  "), True)
check_status(game.run_slash("config on"), True)
assert "/owlframes config" in game.run_slash("config maybe")
check_status(game.run_slash(""), True)

# The client saves plain data and then supplies it to a new Lua state on reload.
for enabled in (True, False):
    if not enabled:
        check_status(game.run_slash("config off"), False)
        check_status(game.run_slash("config off"), False)
    saved_mode = game.OwlUnitFramesDB.configMode
    assert saved_mode is enabled
    lua = new_session()
    game = lua.globals()
    game.OwlUnitFramesDB = lua.table(configMode=saved_mode)
    finish_loading(lua)
    check_status(game.run_slash(""), enabled)
    assert lua.eval('panel("target"):IsVisible()') is enabled

for invalid in ('"corrupt"', '{}', '{configMode = "true", marker = 17}', '{configMode = 1}'):
    lua = new_session()
    lua.execute(f"OwlUnitFramesDB = {invalid}")
    finish_loading(lua)
    game = lua.globals()
    check_status(game.run_slash(""), False)
    assert game.OwlUnitFramesDB.configMode is False, invalid
    if "marker" in invalid:
        assert game.OwlUnitFramesDB.marker == 17

lua = new_session()
finish_loading(lua)
lua.execute(r"""
local player, target = panel("player"), panel("target")
local ellipsis, targetName = target.ellipsis, target.name
local amount = label("target", "LEFT", "BOTTOMLEFT")
local level = label("target", "RIGHT", "BOTTOMRIGHT")
local threat = target.threat
assert(not threat:IsVisible())
assert(not threat.mouse, "the threat artwork must be mouse-transparent")
assert(threat:GetFrameLevel() > healthbar("target"):GetFrameLevel(), "threat track must be above the HP fill")
for _, text in ipairs({amount, level, threat.text}) do
    assert(text:GetParent():GetFrameLevel() > threat:GetFrameLevel(), "labels must be above the threat artwork")
end

units.target = {hp = 15000, max = 20000, name = string.rep("Ш", 25), level = 85, reaction = 2,
    threat = {status = 1, scaled = 67, raw = 147}}
local frameCount = created_frame_count()
local regions = {unpack(threat.regions)}
combat = true
dispatch("PLAYER_TARGET_CHANGED")
assert(targetName.text == string.rep("Ш", 17) and ellipsis.text == "..." and ellipsis:IsVisible())
assert(targetName:GetStringWidth() + ellipsis:GetStringWidth() <= 196)
local _, _, _, nameX, nameY = targetName:GetPoint()
assert(nameX == -6 - ellipsis:GetStringWidth() and nameY == 3, "ellipsis has a fixed slot")
local _, _, _, slotX, slotY = ellipsis:GetPoint()
assert(slotX == -6 and slotY == 3)
assert(level.text == "lv |cffc7404085|r", "hostile level uses the red Wrath difficulty step")
assert(threat:IsVisible() and threat.text.text == "67%",
    "threat uses the third result of UnitDetailedThreatSituation")
check_threat_color(217, 196, 92, true)
check_threat_layout(154, 220)
check_threat_artwork(.67, true)
assert(threat.text.font[2] == 18)
fontWidthScale = 1.60
dispatch("CVAR_UPDATE", "UISCALE")
check_threat_layout(154, 196)
check_threat_artwork(.67, true)
units.target.hp, units.target.max = 312300000, 412400000
dispatch("UNIT_HEALTH", "target")
check_threat_layout(171.2, 196)
local threatFont = threat.text.font[2]
assert(threat.text:IsVisible() and threatFont < 18, "wide HP must shrink the font enough to fit the full number")
for _, value in ipairs({0, 1, 9, 67, 100}) do
    units.target.threat.scaled = value
    dispatch("UNIT_THREAT_SITUATION_UPDATE", "player")
    check_threat_layout(171.2, 196)
    check_threat_artwork(value / 100, value > 0)
    assert(threat:IsVisible() and threat.text:IsVisible())
    assert(threat.text.text == value .. "%" and threat.text.font[2] == threatFont,
        "digit changes cannot alter the fixed anchor or the fitted font")
end
fontWidthScale = 1.76
dispatch("CVAR_UPDATE", "UISCALE")
check_threat_layout(186.72, 189.6)
check_threat_artwork(1, true)
assert(threat.text:IsVisible(), "the fixed digit overlap leaves room for 100% on a narrow bar")
fontWidthScale = 1.77
dispatch("CVAR_UPDATE", "UISCALE")
assert(not threat:IsVisible() and not threat.text:IsVisible(), "the bar hides when no space remains")
fontWidthScale = 1.60
dispatch("DISPLAY_SIZE_CHANGED")
check_threat_layout(171.2, 196)
check_threat_artwork(1, true)
assert(threat.text:IsVisible() and threat.text.text == "100%" and threat.text.font[2] == threatFont)
units.target.hp, units.target.max = 15000, 20000
fontWidthScale = 1
dispatch("UNIT_HEALTH", "target")
check_threat_layout(154, 220)
assert(threat.text.font[2] == 18)

units.target.name = "Ши"
dispatch("UNIT_NAME_UPDATE", "target")
assert(targetName.text == "Ши" and not ellipsis:IsVisible())
assert(select(4, targetName:GetPoint()) == nameX, "short names keep the same right edge")
units.target.name = string.rep("i", 30)
dispatch("UNIT_NAME_UPDATE", "target")
assert(targetName.text == string.rep("i", 30) and not ellipsis:IsVisible(), "character count is not a width measure")
for _, case in ipairs({{84, "b56e45"}, {80, "d9c45c"}, {74, "4aad4a"}, {60, "8f9699"}}) do
    units.target.level = case[1]
    dispatch("UNIT_LEVEL", "target")
    assert(level.text == ("lv |cff" .. case[2] .. case[1] .. "|r"))
end
units.target.level = 85
dispatch("UNIT_LEVEL", "target")
units.player.level = 82
dispatch("UNIT_LEVEL", "player")
assert(level.text == "lv |cffb56e4585|r" and label("player", "LEFT", "BOTTOMLEFT").text == "lv 82")
units.target.level = 9
dispatch("PLAYER_LEVEL_UP")
assert(level.text == "lv |cff8f96999|r")
check_threat_layout(154, 228)
units.target.level = -1
dispatch("UNIT_LEVEL", "target")
assert(level.text == "lv |cffc74040??|r")
check_threat_layout(154, 220)
units.target.level = 9
dispatch("UNIT_LEVEL", "target")
check_threat_layout(154, 228)
units.target = {hp = 15000, max = 20000, name = "Хранитель", level = 83, reaction = 2,
    threat = {status = 1, scaled = 67}}
dispatch("PLAYER_TARGET_CHANGED")
assert(level.text:match("83|r$"))
check_threat_layout(154, 220)
check_threat_artwork(.67, true)

units.target.threat = {status = 0, scaled = 63, raw = 200}
dispatch("UNIT_THREAT_SITUATION_UPDATE", "player")
assert(threat:IsVisible() and threat.text.text == "63%")
check_threat_artwork(.63, false)
check_threat_color(27, 16, 19)
units.target.threat.scaled = 0
dispatch("UNIT_THREAT_SITUATION_UPDATE", "player")
assert(threat:IsVisible() and threat.text.text == "0%")
check_threat_artwork(0, false)
check_threat_color(27, 16, 19)
units.target.threat = {status = 2, scaled = 84}
dispatch("UNIT_THREAT_LIST_UPDATE", "target")
check_threat_artwork(.84, true)
check_threat_color(181, 110, 69, true)
units.target.level = 80
dispatch("UNIT_LEVEL", "target")
units.target.threat = {status = 3, scaled = 128}
dispatch("UNIT_THREAT_LIST_UPDATE", "target")
assert(threat.text:IsVisible() and threat.text.text == "100%")
check_threat_layout(154, 220)
check_threat_artwork(1, true)
check_threat_color(199, 64, 64, true)
for _, invalid in ipairs({-1, math.huge, 0/0, "84"}) do
    units.target.threat.scaled = invalid
    dispatch("UNIT_THREAT_LIST_UPDATE", "target")
    assert(not threat:IsVisible() and not threat.text:IsVisible() and threat.text.text == "")
    check_threat_glow_hidden()
end
units.target.threat.scaled = 100
dispatch("UNIT_THREAT_LIST_UPDATE", "target")
check_threat_artwork(1, true)
units.target.dead = true
dispatch("UNIT_HEALTH", "target")
assert(not threat:IsVisible() and threat.text.text == "")
check_threat_glow_hidden()
units.target.dead = false
units.target.level = 84
units.target.reaction = 5
dispatch("UNIT_FACTION", "player")
assert(not threat:IsVisible() and level.text == "lv |cffd9c45c84|r")

units.target = {hp = 20, max = 30, class = "MAGE", level = 71, reaction = 2, realm = "Circle",
    name = string.rep("Ш", 25)}
dispatch("PLAYER_TARGET_CHANGED")
assert(targetName.text == units.target.name and targetName.font[2] < 14
    and targetName:GetStringWidth() + ellipsis:GetStringWidth() <= 196)
assert(select(4, targetName:GetPoint()) == nameX, "player targets keep the same right edge")
assert(not ellipsis:IsVisible() and not threat:IsVisible())
check_threat_glow_hidden()
units.target.name = "Ник"
dispatch("UNIT_NAME_UPDATE", "target")
assert(targetName.text == "Ник" and targetName.font[2] == 14)
units.target = nil
dispatch("PLAYER_TARGET_CHANGED")
assert(targetName.text == "" and level.text == "" and not threat:IsVisible())
check_threat_glow_hidden()
assert(created_frame_count() == frameCount, "combat updates must reuse the initialized frames")
assert(#threat.regions == 27 and #threat.regions == #regions, "combat updates must reuse the existing artwork")
for index, texture in ipairs(threat.regions) do assert(texture == regions[index]) end

local icons = player.icons
local function shown(key) return icons[key]:IsVisible() end
local function centeredStatuses()
    local left, right
    for _, key in ipairs({"combat", "rest", "afk", "dnd"}) do
        local icon = icons[key]
        if shown(key) then
            local point, reference, relativePoint, x, y = icon:GetPoint()
            assert(point == "TOPLEFT" and reference == player and y == 9,
                "status icons must continue to overlap the lower HP edge")
            if relativePoint == "BOTTOM" then x = x + player.width / 2
            else assert(relativePoint == "BOTTOMLEFT") end
            left = math.min(left or x, x)
            right = math.max(right or x + icon.width, x + icon.width)
        end
    end
    assert(left and math.abs((left + right) / 2 - player.width / 2) < 0.001,
        "the visible status group must be centered on the player HP bar")
    return left, right
end
local atlas = "Interface\\AddOns\\OwlStyle\\Media\\Icons\\UnitFrames.tga"
local artwork = {}
for index, key in ipairs({"damage", "tank", "healer", "leader", "assistant", "loot",
    "maintank", "mainassist", "combat", "rest", "afk", "dnd"}) do
    local icon = icons[key]
    assert(icon.width == 18 and icon.height == 18 and not icon.mouse, key .. " slot must be 18x18 and mouse-transparent")
    assert(#icon.regions == 2, key .. " must have exactly two atlas textures")
    local shadow, foreground = unpack(icon.regions)
    artwork[key] = {icon, shadow, foreground}
    local left = ((index - 1) % 4) / 4
    local top = math.floor((index - 1) / 4) / 4
    for _, texture in ipairs({shadow, foreground}) do
        assert(texture.kind == "Texture" and texture.texture == atlas, key .. " must use the shared atlas")
        local u1, u2, v1, v2 = unpack(texture.texCoord)
        assert(u1 == left and u2 == left + .25 and v1 == top and v2 == top + .25,
            key .. " selected the wrong atlas cell")
    end
    local point, reference, relativePoint, x, y = shadow:GetPoint()
    assert(shadow.layer == "BACKGROUND" and point == "TOPLEFT" and reference == icon and relativePoint == "TOPLEFT"
        and x == 0 and y == -1 and shadow.width == 18 and shadow.height == 18,
        key .. " shadow must be offset down one unit")
    assert(foreground.layer == "ARTWORK" and foreground.allPoints == icon, key .. " foreground must cover the slot")
    for channel = 1, 3 do
        assert(shadow.color[channel] == OwlStyle.colors.track[channel] and foreground.color[channel] == 1,
            key .. " must use the shared shadow and white foreground colors")
    end
end
for _, key in ipairs({"leader", "assistant", "loot", "maintank", "mainassist", "tank", "healer", "damage", "rest", "afk", "dnd"}) do
    assert(not shown(key), "an unrelated icon was shown: " .. key)
end
assert(shown("combat"))
centeredStatuses()
flags.resting, flags.afk = true, true
dispatch("PLAYER_UPDATE_RESTING")
dispatch("PLAYER_FLAGS_CHANGED", "player")
assert(shown("combat") and not shown("rest") and shown("afk") and not shown("dnd"))
centeredStatuses()
flags.dnd = true
dispatch("PLAYER_FLAGS_CHANGED", "player")
assert(shown("afk") and not shown("dnd"))
flags.afk = false
dispatch("PLAYER_FLAGS_CHANGED", "player")
assert(not shown("afk") and shown("dnd"))
centeredStatuses()
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(shown("rest") and not shown("combat"))
centeredStatuses()

group.raid, group.raidLeader, group.raidOfficer = 3, true, true
units.raid2 = units.player
group.lootMethod, group.raidMaster, group.MAINTANK, group.damage = "master", 2, true, true
dispatch("RAID_ROSTER_UPDATE")
dispatch("PLAYER_ROLES_ASSIGNED")
assert(shown("leader") and not shown("assistant") and shown("loot") and shown("maintank") and shown("damage"))
group.raidLeader, group.MAINTANK, group.MAINASSIST = false, false, true
group.damage, group.healer = false, true
dispatch("PARTY_LEADER_CHANGED")
dispatch("PLAYER_ROLES_ASSIGNED")
assert(not shown("leader") and shown("assistant") and shown("loot")
    and not shown("maintank") and shown("mainassist") and shown("healer") and not shown("damage"))
group.raid, group.party, group.partyLeader, group.raidMaster, group.partyMaster = 0, 1, true, nil, 0
group.healer, group.tank = false, true
dispatch("PARTY_MEMBERS_CHANGED")
dispatch("PARTY_LOOT_METHOD_CHANGED")
assert(shown("leader") and shown("loot") and not shown("assistant") and shown("tank") and not shown("healer"))
group.party = 0
dispatch("PARTY_MEMBERS_CHANGED")
assert(not shown("leader") and not shown("loot") and not shown("mainassist") and not shown("tank"))

run_slash("config on")
assert(shown("leader") and shown("loot") and shown("damage") and shown("combat") and not shown("rest"))
centeredStatuses()
run_slash("config off")
assert(not shown("leader") and not shown("damage") and not shown("combat") and shown("rest") and shown("dnd"))
centeredStatuses()
assert(created_frame_count() == frameCount, "icon state and preview changes must reuse the initialized frames")
for key, regions in pairs(artwork) do
    local icon = player.icons[key]
    assert(icon == regions[1] and #icon.regions == 2 and icon.regions[1] == regions[2] and icon.regions[2] == regions[3],
        key .. " must reuse both atlas regions across live and preview updates")
end

local _, _, _, roleX, roleY = icons.damage:GetPoint()
local playerLevel = label("player", "LEFT", "BOTTOMLEFT")
local _, _, _, levelX, _ = playerLevel:GetPoint()
local statusLeft, statusRight = centeredStatuses()
local playerHealth = label("player", "RIGHT", "BOTTOMRIGHT")
assert(icons.damage.width == 18 and icons.damage.height == 18 and roleY == 9)
assert(roleX + 18 < levelX and levelX + playerLevel:GetStringWidth() < statusLeft)
assert(statusRight < player.width - 6 - playerHealth:GetStringWidth())
""")

lua = new_session()
finish_loading(lua)
lua.execute(r"""
local player, target = panel("player"), panel("target")
local amount = label("target", "LEFT", "BOTTOMLEFT")
local percent, center = label("target", "LEFT", "TOPLEFT"), label("target", "CENTER")
local bar = healthbar("target")
local function expectColor(color, message)
    assert(bar.color[1] == color[1] and bar.color[2] == color[2] and bar.color[3] == color[3], message)
end
units.target = {hp = 40000, max = 80000, reaction = 2}
combat = true
dispatch("PLAYER_TARGET_CHANGED")
assert(target:IsVisible() and amount.text == "40к / 80к" and percent.text == "50%" and bar.value / bar.maximum == .5)
assert(not TargetFrame:IsVisible(), "native target must remain suppressed when it shows again")
expectColor(OwlStyle.colors.reaction.hostile)
units.target.reaction = 4
dispatch("UNIT_FACTION", "target")
expectColor(OwlStyle.colors.reaction.neutral)
units.target.reaction = 5
dispatch("UNIT_FACTION", "target")
expectColor(OwlStyle.colors.reaction.friendly)
units.target.reaction = 2
dispatch("UNIT_FACTION", "player")
expectColor(OwlStyle.colors.reaction.hostile, "player faction changes must update the selected NPC")

units.target = {hp = 2500, max = 10000, class = "MAGE", reaction = 5}
dispatch("PLAYER_TARGET_CHANGED")
assert(amount.text == "2.5к / 10к" and percent.text == "25%")
expectColor(OwlStyle.colors.class.MAGE)
units.target.hp = 1500
dispatch("UNIT_HEALTH", "target")
assert(amount.text == "1.5к / 10к" and percent.text == "15%")
units.target.max = 20000
dispatch("UNIT_MAXHEALTH", "target")
assert(amount.text == "1.5к / 20к" and percent.text == "8%")
units.target.max = 0
dispatch("UNIT_MAXHEALTH", "target")
assert(amount.text == "1.5к / —" and percent.text == "—" and bar.value == 0)
units.target.max = nil
dispatch("UNIT_MAXHEALTH", "target")
assert(amount.text == "1.5к / —" and percent.text == "—" and bar.value == 0)
units.target.hp, units.target.max = nil, 20000
dispatch("UNIT_HEALTH", "target")
assert(amount.text == "— / 20к" and percent.text == "—" and bar.value == 0)

units.target.offline = true
dispatch("UNIT_HEALTH", "target")
assert(center.text == "Не в сети" and amount.text == "" and percent.text == "" and bar.value == 0)
units.target.offline, units.target.ghost = false, true
dispatch("PLAYER_FLAGS_CHANGED", "target")
assert(center.text == "Призрак" and amount.text == "" and percent.text == "")
units.target.ghost, units.target.dead, units.target.hp = false, true, 0
dispatch("UNIT_HEALTH", "target")
assert(center.text == "Мёртв" and amount.text == "" and percent.text == "")
units.target.dead, units.target.hp, units.target.max = false, 1000, 1000
dispatch("UNIT_HEALTH", "target")
assert(center.text == "" and amount.text == "1к / 1к" and percent.text == "100%")

target:OnEnter()
assert(GameTooltip.unit == "target")
target:OnLeave()
assert(not GameTooltip.unit)
spellTargeting = true
rightClick(target)
assert(not spellTargeting and not DropDownList1:IsVisible(), "right click cancels spell targeting before opening a menu")
rightClick(target)
assert(openMenuUnit == "target" and DropDownList1:IsVisible() and DropDownList1.anchor == "TargetFrame",
    "target right-click must open the original Blizzard button's menu")
units.target.range = {[1] = true, [2] = true}
UnitPopup_OnUpdate()
assert(DropDownList1.enabled.TRADE and DropDownList1.enabled.INSPECT)
units.target.range = {[1] = true, [2] = false}
UnitPopup_OnUpdate()
assert(not DropDownList1.enabled.TRADE and DropDownList1.enabled.INSPECT, "trade must disable at its distance limit")
units.target.range[1] = false
UnitPopup_OnUpdate()
assert(not DropDownList1.enabled.INSPECT, "inspect must disable when the target moves farther away")
rightClick(player)
assert(openMenuUnit == "player" and DropDownList1.anchor == "PlayerFrame")

units.target = nil
dispatch("PLAYER_TARGET_CHANGED")
assert(not target:IsVisible() and amount.text == "" and percent.text == "")
assert(string.find(run_slash("config on"), "включится после боя", 1, true))
run_slash("config off")
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(not target:IsVisible() and not OwlUnitFramesDB.configMode, "the last request supersedes a pending change")
combat = true
assert(string.find(run_slash("config on"), "после боя", 1, true))
assert(OwlUnitFramesDB.configMode and not target:IsVisible())
resize(1200)
assert(select(5, player:GetPoint()) == 200)
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(target:IsVisible() and amount.text == "186.4к / 255.3к" and percent.text == "73%"
    and select(5, player:GetPoint()) == 300)
combat = true
assert(string.find(run_slash("config off"), "выключится после боя", 1, true))
assert(target:IsVisible() and amount.text == "186.4к / 255.3к" and percent.text == "73%")
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(not target:IsVisible() and not OwlUnitFramesDB.configMode)
""")

lua = new_session()
lua.execute('combat = true; OwlUnitFramesDB = {configMode = true}')
finish_loading(lua)
lua.execute(r"""
assert(not panel("player") and PlayerFrame:IsVisible() and TargetFrame:IsVisible())
assert(PetFrame:GetParent() == PlayerFrame and PetFrame:IsVisible())
assert(string.find(run_slash(""), "после боя", 1, true))
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(panel("player"):IsVisible() and panel("target"):IsVisible() and not PlayerFrame:IsVisible())
""")

lua = new_session()
finish_loading(lua)
lua.execute(r"""
local player, target = panel("player"), panel("target")
combat = true
setVehicleUI(true)
assert(PlayerFrame:IsVisible() and not player:IsVisible(), "vehicle control must expose the stock vehicle panel in combat")
assert(UnitHealth(PlayerFrame.unit) == 87000 and PetFrame:IsVisible() and PetFrame.unit == "player")
rightClick(PlayerFrame)
assert(openMenuUnit == "vehicle")
assert(not TargetFrame:IsVisible())
run_slash("config on")
assert(not target:IsVisible(), "preview changes wait until combat ends")
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(target:IsVisible() and PlayerFrame:IsVisible() and not player:IsVisible(), "preview must preserve the vehicle frame")
combat = true
run_slash("config off")
setVehicleUI(false)
assert(player:IsVisible() and not PlayerFrame:IsVisible() and PetFrame.unit == "pet")
assert(target:IsVisible() and not player.mouse, "leaving the vehicle must preserve the current preview until combat ends")
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(player:IsVisible() and player.mouse and not target:IsVisible())
rightClick(player)
assert(openMenuUnit == "player")
""")

lua = new_session()
finish_loading(lua)
lua.execute(r"""
local target = panel("target")
local name, ellipsis = target.name, target.ellipsis
local function check_width()
    local measured = name:GetStringWidth() + ellipsis:GetStringWidth()
    assert(measured <= 196, "the current name and ellipsis must still fit after font metrics change")
    local x = select(4, name:GetPoint())
    assert(math.abs(x + 6 + ellipsis:GetStringWidth()) < 0.0001, "the reserved ellipsis slot must be remeasured")
end
units.target = {hp = 15000, max = 20000, name = string.rep("Ш", 25), level = 85, reaction = 2}
dispatch("PLAYER_TARGET_CHANGED")
assert(name.text == string.rep("Ш", 17))
check_width()
fontWidthScale = 1.04
resize(UIParent.height)
dispatch("UNIT_NAME_UPDATE", "target")
check_width()
assert(name.text == string.rep("Ш", 16) and ellipsis:IsVisible())
fontWidthScale = 1
dispatch("CVAR_UPDATE", "UISCALE")
check_width()
assert(name.text == string.rep("Ш", 17))

units.target.class, units.target.realm = "MAGE", "Circle"
dispatch("PLAYER_TARGET_CHANGED")
local initialFont = name.font[2]
fontWidthScale = 1.15
dispatch("DISPLAY_SIZE_CHANGED")
check_width()
assert(name.text == units.target.name and name.font[2] < initialFont and not ellipsis:IsVisible())

combat = true
fontWidthScale = 1.2
dispatch("CVAR_UPDATE", "UISCALE")
combat = false
dispatch("PLAYER_REGEN_ENABLED")
check_width()
assert(name.text == units.target.name)

units.target = nil
dispatch("PLAYER_TARGET_CHANGED")
fontWidthScale = 1
dispatch("DISPLAY_SIZE_CHANGED")
assert(name.text == "" and not ellipsis:IsVisible())
run_slash("config on")
local demoText = name.text
fontWidthScale = 1.4
dispatch("CVAR_UPDATE", "UISCALE")
check_width()
assert(#name.text < #demoText and ellipsis:IsVisible(), "preview name must also fit again")
assert(OwlUnitFramesDB.configMode and target.threat.text.text == "67%")
""")

lua = new_session()
lua.execute('advance_time(2); assert(not threatQueries)')
finish_loading(lua)
lua.execute(r"""
local threat = panel("target").threat
advance_time(2)
assert(not threatQueries, "no threat API query without a target")
units.target = {hp = 15000, max = 20000, name = "Хранитель", level = 85, reaction = 2,
    threat = {status = 0, scaled = 67, raw = 80}}
combat = true
dispatch("PLAYER_TARGET_CHANGED")
local queries = threatQueries
assert(threat.text.text == "67%")
units.target.threat.scaled = 51
advance_time(0.25)
assert(threatQueries == queries and threat.text.text == "67%")
advance_time(0.25)
assert(threatQueries == queries + 1 and threat.text.text == "51%",
    "threat must update after movement without a health or threat event")

units.target.threat = nil
advance_time(0.5)
assert(not threat:IsVisible() and threat.text.text == "")
units.target.threat = {status = 0, scaled = 63}
queries = threatQueries
advance_time(3)
assert(threatQueries == queries + 1 and threat:IsVisible() and threat.text.text == "63%",
    "new data must restore the hidden bar, with one query even after a long frame")
units.target.threat.scaled = 73
dispatch("UNIT_THREAT_SITUATION_UPDATE", "player")
assert(threat.text.text == "73%", "ordinary threat events still update immediately")

queries = threatQueries
units.target.dead = true
advance_time(0.5)
assert(threatQueries == queries and not threat:IsVisible())
units.target.dead, units.target.reaction = false, 5
advance_time(0.5)
assert(threatQueries == queries and not threat:IsVisible())
units.target.reaction = 2
UIParent:Hide()
advance_time(0.5)
assert(threatQueries == queries, "hidden target frame must not poll")
UIParent:Show()
combat = false
dispatch("PLAYER_REGEN_ENABLED")
units.target.level = 9
units.target.threat = {status = 3, scaled = 100}
dispatch("UNIT_LEVEL", "target")
assert(threat.text.text == "100%")
check_threat_layout(154, 228)
check_threat_artwork(1, true)
check_threat_color(199, 64, 64, true)
run_slash("config on")
queries = threatQueries
advance_time(3)
assert(threatQueries == queries and threat.text.text == "67%", "preview must not poll live threat")
check_threat_layout(154, 220)
check_threat_artwork(.67, false)
check_threat_color(27, 16, 19)
run_slash("config off")
assert(threat.text.text == "100%")
check_threat_layout(154, 228)
check_threat_artwork(1, true)
check_threat_color(199, 64, 64, true)
""")

print("PASS: Lua 5.1; OwlUnitFrames HP, names, difficulty, scaled threat, group/status icons, secure visibility and preview.")
