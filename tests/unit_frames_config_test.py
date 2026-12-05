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
    if frame.template == "SecureUnitButtonTemplate" or frame.template == "SecureHandlerBaseTemplate"
            or frame.nativeAction or visibilityDrivers[frame] then
        assert(not combat or secureExecution, "addon modified a protected frame during combat")
    end
end
function methods:RegisterEvent(event) self.events[event] = true end
function methods:UnregisterEvent(event) self.events[event] = nil end
function methods:UnregisterAllEvents() self.events = {} end
function methods:SetScript(script, handler) self[script] = handler end
function methods:HookScript(script, handler)
    local original = self[script]
    self[script] = function(...)
        if original then original(...) end
        handler(...)
    end
end
function methods:WrapScript(frame, script, body)
    assert(not combat and self.template=="SecureHandlerBaseTemplate")
    assert(script=="OnShow" or script=="OnHide")
    local original, header = frame[script], self
    local snippet = assert(loadstring(body))
    setfenv(snippet, {owner=header, self=frame})
    frame[script] = function(...)
        -- Wrath GetFrameHandle(frame,true) rejects merely implicit protection.
        if frame.template=="SecureHandlerBaseTemplate" or frame.nativeAction then
            local previous = secureExecution
            secureExecution = true
            snippet()
            secureExecution = previous
        end
        if original then original(...) end
    end
end
function methods:SetAttribute(key, value) protected(self); self.attrs[key] = value end
function methods:GetAttribute(key) return self.attrs[key] end
function methods:EnableMouse(enabled) protected(self); self.mouse = enabled end
function methods:EnableKeyboard(enabled) self.keyboard = enabled end
function methods:EnableMouseWheel(enabled) self.mouseWheel = enabled end
function methods:Enable() self.disabled = false end
function methods:Disable() self.disabled = true end
function methods:IsEnabled() return not self.disabled end
function methods:GetName() return self.nativeName end
function methods:GetID() return self.id end
function methods:SetID(value) self.id = value end
function methods:SetCooldown(start,duration)
    self.cooldownStart, self.cooldownDuration = start,duration
    self.cooldownWrites=(self.cooldownWrites or 0)+1
end
function methods:SetFrameStrata(strata) self.strata = strata end
function methods:SetBackdrop(backdrop) self.backdrop = backdrop end
function methods:SetBackdropColor(...) self.backdropColor = {...} end
function methods:SetBackdropBorderColor(...) self.borderColor = {...} end
function methods:SetJustifyH(value) self.justifyH = value end
function methods:GetFontString()
    self.fontString = self.fontString or self:CreateFontString()
    return self.fontString
end
function methods:RegisterForClicks(...) protected(self); self.clicks = {...} end
function methods:GetParent() return self.nativeParent end
function methods:SetParent(parent) protected(self); self.parent, self.nativeParent = parent, parent end
function methods:SetWidth(width) protected(self); self.width = width end
function methods:SetHeight(height) protected(self); self.height = height end
function methods:GetWidth() return self.width end
function methods:GetHeight() return self.height end
function methods:SetScale(scale) self.scale = scale end
function methods:GetEffectiveScale()
    return (self.scale or 1) * (self.nativeParent and self.nativeParent:GetEffectiveScale() or 1)
end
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
    return self.shown and (not self.nativeParent or self.nativeParent:IsVisible())
end
function methods:IsShown() return self.shown end
local function notifyVisibility(frame, visible)
    local handler = visible and frame.OnShow or (not visible and frame.OnHide)
    if handler then handler(frame) end
    for _, child in ipairs(frame.children) do
        if child.shown then notifyVisibility(child, visible) end
    end
end
local function setShown(frame, shown)
    if frame.shown == shown then return end
    frame.shown = shown
    if not frame.nativeParent or frame.nativeParent:IsVisible() then notifyVisibility(frame, shown) end
end
function methods:Show() protected(self); setShown(self, true) end
function methods:Hide() protected(self); setShown(self, false) end
function methods:SetTexture(texture) self.texture = texture end
function methods:SetTexCoord(...) self.texCoord = {...} end
function methods:SetVertexColor(...) self.color = {...} end
function methods:SetBlendMode(mode) self.blend = mode end
function methods:SetDrawLayer(layer) self.layer = layer end
function methods:SetAlpha(alpha) assert(alpha >= 0 and alpha <= 1); self.alpha = alpha end
function methods:GetAlpha() return self.alpha or 1 end
function methods:SetStatusBarTexture(texture)
    self.texture = texture
    self.statusTexture = self.statusTexture or {SetAlpha = function(region, alpha) region.alpha = alpha end}
end
function methods:GetStatusBarTexture() return self.statusTexture end
function methods:SetStatusBarColor(...) self.color = {...} end
function methods:SetMinMaxValues(minimum, maximum) self.maximum = maximum end
function methods:SetValue(value)
    assert(value == value and value >= 0 and value <= self.maximum)
    self.value = value
end
function methods:SetFont(...) self.font = {...}; return true end
function methods:SetTextColor(...) self.color = {...} end
function methods:SetText(text)
    self.text = text or ""
    if self.OnTextChanged then self:OnTextChanged(false) end
end
function methods:GetText() return self.text end
function methods:SetAutoFocus(value) self.autoFocus = value end
function methods:SetMaxLetters(value) self.maxLetters = value end
function methods:SetTextInsets(...) self.textInsets = {...} end
function methods:SetScrollChild(child) self.scrollChild = child end
function methods:SetOwner(...) self.owner = {...} end
function methods:SetHyperlink(link) self.link = link end
function methods:SetFocus() self.focus = true end
function methods:ClearFocus() self.focus = false end
function methods:HasFocus() return self.focus == true end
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
        kind = kind, parent = parent, nativeParent = parent, template = template, shown = true, mouse = kind == "Button",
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
    frame.nativeName = name
    protected(frame)
    frames[#frames+1] = frame
    if parent then parent.children[#parent.children+1] = frame end
    if name then _G[name] = frame end
    return frame
end

UIParent = object("Frame")
UIParent.width = 1200
UIParent.height = 800
CharacterFrame = object("Frame",UIParent)
CharacterFrame:Hide()
for slot,name in pairs({[10]="CharacterHandsSlot",[13]="CharacterTrinket0Slot",[14]="CharacterTrinket1Slot",[15]="CharacterBackSlot"}) do
    local control=CreateFrame("Button",name,CharacterFrame)
    control:SetID(slot)
    CreateFrame("Cooldown",name.."Cooldown",control,"CooldownFrameTemplate")
end
function PaperDollItemSlotButton_Update(button)
    local start,duration,enabled=GetInventoryItemCooldown("player",button:GetID())
    local cooldown=_G[button:GetName().."Cooldown"]
    cooldown:SetCooldown(start,duration)
    if enabled==1 and duration>0 then cooldown:Show() else cooldown:Hide() end
end
InterfaceOptionsFrame = object("Frame", UIParent)
GameMenuFrame = object("Frame", UIParent)
InterfaceOptionsFrame:Hide(); GameMenuFrame:Hide()
addonCategories = {}
function InterfaceOptions_AddCategory(frame) addonCategories[#addonCategories+1] = frame end
function GetBindingText(key) return key or "" end
-- Native action buttons retain their secure parents, page attributes and handlers.
MainMenuBar = object("Frame", UIParent)
MainMenuBarArtFrame = object("Frame", MainMenuBar)
BonusActionBarFrame = object("Frame", MainMenuBar)
BonusActionBarFrame:Hide()
function nativeBonusVisible(shown)
    local previous = secureExecution
    secureExecution = true
    setShown(BonusActionBarFrame, shown)
    secureExecution = previous
end
VehicleMenuBar = object("Frame", UIParent)
nativeActions = {}
for _, spec in ipairs({
    {"Action", MainMenuBarArtFrame}, {"BonusAction", BonusActionBarFrame},
    {"MultiBarBottomLeft", nil, 6}, {"MultiBarBottomRight", nil, 5},
    {"MultiBarRight", nil, 3}, {"MultiBarLeft", nil, 4},
    {"VehicleMenuBarAction", VehicleMenuBar},
}) do
    local prefix, parent = spec[1], spec[2]
    if not parent then
        parent = object("Frame", UIParent)
        parent.attrs.actionpage = spec[3]
        _G[prefix] = parent
    end
    for i = 1, 12 do
        local button = object("CheckButton", parent, "ActionBarButtonTemplate")
        button.nativeAction, button.id = true, i
        button.width, button.height = 36, 36
        button:SetPoint("LEFT", parent, "LEFT", i*42, 0)
        button.attrs["useparent-actionpage"] = true
        button.OnClick = function() end
        _G[prefix.."Button"..i] = button
        nativeActions[#nativeActions+1] = {button=button, parent=parent,
            onClick=button.OnClick, point=button.points[1], attrs=button.attrs}
    end
end
function SetBinding() error("Owl must not assign player bindings") end
function SetBindingClick() error("Owl must not replace player bindings") end
function SaveBindings() error("Owl must not save player bindings") end
-- Native bottom UI: ordinary utility controls plus protected form buttons.
function nativeBottomButton(name, width, height, parent)
    local frame = object("Button", parent or MainMenuBarArtFrame)
    frame.width, frame.height = width, height
    frame:SetPoint("BOTTOMLEFT", MainMenuBarArtFrame, "BOTTOMLEFT", 100, 2)
    frame.OnClick = function() end
    _G[name] = frame
    return frame
end
nativeBottomNames = {"CharacterMicroButton","SpellbookMicroButton","TalentMicroButton",
    "AchievementMicroButton","QuestLogMicroButton","SocialsMicroButton","PVPMicroButton",
    "LFDMicroButton","MainMenuMicroButton","HelpMicroButton","KeyRingButton",
    "CharacterBag3Slot","CharacterBag2Slot","CharacterBag1Slot","CharacterBag0Slot",
    "MainMenuBarBackpackButton"}
for i, name in ipairs(nativeBottomNames) do
    nativeBottomButton(name, i<=10 and 28 or i==11 and 18 or 37, i<=10 and 58 or i==11 and 39 or 37)
end
MainMenuExpBar = object("StatusBar", MainMenuBar)
MainMenuExpBar.width, MainMenuExpBar.height = 1024, 13
MainMenuExpBar:SetMinMaxValues(0,100); MainMenuExpBar:SetValue(25)
ReputationWatchBar = object("Frame", MainMenuBar)
ReputationWatchBar.width, ReputationWatchBar.height = 1024, 11
ReputationWatchBar:Hide()
ReputationWatchStatusBar = object("StatusBar", ReputationWatchBar)
ReputationWatchStatusBar.width, ReputationWatchStatusBar.height = 1024, 8
ReputationWatchBarOverlayFrame = object("Frame", ReputationWatchStatusBar)
ReputationWatchStatusBarText = object("FontString", ReputationWatchBarOverlayFrame)
ExhaustionTick = object("Button", MainMenuBar)
for _, name in ipairs({"MainMenuBarLeftEndCap","MainMenuBarRightEndCap","MainMenuBarPageNumber",
    "ActionBarUpButton","ActionBarDownButton","MainMenuBarMaxLevelBar","MainMenuBarPerformanceBarFrame",
    "BonusActionBarTexture0","BonusActionBarTexture1","SlidingActionBarTexture0","SlidingActionBarTexture1",
    "ShapeshiftBarLeft","ShapeshiftBarMiddle","ShapeshiftBarRight"}) do
    _G[name] = object("Frame", MainMenuBar)
end
for i=0,3 do
    _G["MainMenuBarTexture"..i] = object("Texture", MainMenuBarArtFrame)
    _G["MainMenuXPBarTexture"..i] = object("Texture", MainMenuExpBar)
    _G["ReputationWatchBarTexture"..i] = object("Texture", ReputationWatchStatusBar)
    _G["ReputationXPBarTexture"..i] = object("Texture", ReputationWatchStatusBar)
end
ShapeshiftBarFrame = object("Frame", MainMenuBar)
ShapeshiftBarFrame.nativeAction = true
for i=1,10 do
    local b = nativeBottomButton("ShapeshiftButton"..i,30,30,ShapeshiftBarFrame)
    b.nativeAction, b.id = true, i
end
numForms = 6
NUM_SHAPESHIFT_SLOTS = 10
function GetNumShapeshiftForms() return numForms end
function UIParent_ManageFramePositions()
    for _, name in ipairs({"ShapeshiftBarLeft","ShapeshiftBarMiddle","ShapeshiftBarRight"}) do _G[name]:Show() end
    if not ShapeshiftBarFrame.ignoreFramePositionManager then
        ShapeshiftBarFrame:ClearAllPoints()
        ShapeshiftBarFrame:SetPoint("BOTTOMLEFT",MainMenuBar,"TOPLEFT",30,0)
    end
end
function ShapeshiftBar_Update()
    local before = secureExecution; secureExecution = true
    for i=1,10 do if i<=numForms then _G["ShapeshiftButton"..i]:Show() else _G["ShapeshiftButton"..i]:Hide() end end
    ShapeshiftButton1:ClearAllPoints(); ShapeshiftButton1:SetPoint("BOTTOMLEFT",ShapeshiftBarFrame,"BOTTOMLEFT",12,3)
    if numForms>0 then ShapeshiftBarFrame:Show() else ShapeshiftBarFrame:Hide() end
    UIParent_ManageFramePositions()
    secureExecution = before
end
function UpdateMicroButtons() end
function VehicleMenuBar_MoveMicroButtons()
    CharacterMicroButton:SetParent(vehicleUI and VehicleMenuBar or MainMenuBarArtFrame)
    CharacterMicroButton:ClearAllPoints(); CharacterMicroButton:SetPoint("BOTTOMLEFT",CharacterMicroButton:GetParent(),"BOTTOMLEFT",552,2)
    UpdateMicroButtons()
end
function MainMenuBar_UpdateKeyRing() KeyRingButton:Show() end
function MainMenuExpBar_Update() MainMenuExpBar:SetValue(xpValue or 25) end
function ExhaustionTick_OnEvent() if MainMenuExpBar:IsShown() then ExhaustionTick:Show() else ExhaustionTick:Hide() end end
function ReputationWatchBar_Update(newLevel)
    local level = newLevel or units.player.level
    if watchedFaction then
        ReputationWatchBar:Show()
        ReputationWatchStatusBar:SetMinMaxValues(0,3000); ReputationWatchStatusBar:SetValue(repValue or 400)
        ReputationWatchStatusBarText:SetText(watchedFaction)
        ReputationWatchStatusBar:SetHeight(level<80 and 8 or 13)
        ReputationWatchBar:ClearAllPoints(); ReputationWatchBar:SetPoint("BOTTOM",MainMenuBar,"TOP",0,-3)
    else ReputationWatchBar:Hide() end
    if level<80 and not xpDisabled then MainMenuExpBar:Show(); MainMenuExpBar.pauseUpdates=nil; MainMenuBarMaxLevelBar:Hide()
    else MainMenuExpBar:Hide(); MainMenuExpBar.pauseUpdates=true; MainMenuBarMaxLevelBar:Show() end
    MainMenuExpBar_Update()
    UIParent_ManageFramePositions()
end
cursorX, cursorY = 300, 500
function GetCursorPosition() return cursorX, cursorY end
function hooksecurefunc(object, name, hook)
    if type(object) == "string" then object, name, hook = _G, object, name end
    local original = assert(object[name])
    object[name] = function(...)
        original(...)
        hook(...)
    end
end
PlayerFrame = object("Button", UIParent, "SecureUnitButtonTemplate")
TargetFrame = object("Button", UIParent, "SecureUnitButtonTemplate")
PetFrame = object("Button", PlayerFrame, "SecureUnitButtonTemplate")
CastingBarFrame = object("Frame", UIParent)
CastingBarFrame:RegisterEvent("UNIT_SPELLCAST_START")
PetFrame:SetPoint("TOPLEFT", PlayerFrame, "TOPLEFT", 80, -60)
FocusFrame = object("Button", UIParent, "SecureUnitButtonTemplate")
PartyMemberFrame1 = object("Button", UIParent, "SecureUnitButtonTemplate")
TargetFrameDropDown = object("Frame", TargetFrame, "UIDropDownMenuTemplate")
PlayerFrameDropDown = object("Frame", PlayerFrame, "UIDropDownMenuTemplate")
function InCombatLockdown() return combat end
function UnitHasVehicleUI(unit) assert(unit == "player"); return vehicleUI end

units = {player = {hp = 24350, max = 30000, class = "DRUID", reaction = 5, name = "ПроверочнаяСова",
    realm = "Circle", level = 80, powerType = 0, powerToken = "MANA", power = 3200, maxPower = 8000}}
setmetatable(units, {__index = function(self, unit)
    if unit == "targettarget" then
        local target = self.target
        return target and target.target
    end
end})
group, flags = {}, {}
local now = 0
function GetTime() return now end
mainSpeed, offSpeed, rangedSpeed = 2, nil, 2.8
function UnitAttackSpeed(unit) assert(unit == "player"); return mainSpeed, offSpeed end
function UnitRangedDamage(unit) assert(unit == "player"); return rangedSpeed end
function UnitDamage(unit)
    assert(unit == "player")
    return 100, 120, offSpeed and 10 or 0, offSpeed and 20 or 0
end
local swingSpellNames = {
    [75] = "Автоматическая стрельба", [5019] = "Выстрел",
    [78] = "Удар героя", [845] = "Рассекающий удар", [6807] = "Трепка",
    [2973] = "Удар ящера", [56815] = "Рунический удар",
    [1464] = "Мощный удар",
    [12281] = "Специализация на владении мечами",
}
function GetSpellInfo(id) return swingSpellNames[id] end
local channelNames = {[1120]="Похищение души", [689]="Похищение жизни", [5138]="Похищение маны",
    [5740]="Огненный ливень", [740]="Спокойствие", [16914]="Гроза", [15407]="Пытка разума",
    [48045]="Иссушение разума", [47540]="Исповедь", [5143]="Чародейские стрелы", [10]="Снежная буря",
    [12051]="Прилив сил", [1510]="Град стрел"}
local swingInfo = GetSpellInfo
function GetSpellInfo(id) return channelNames[id] or swingInfo(id), "", "Interface\\Icons\\Spell_Nature_Cyclone" end
activeCasts, activeChannels = {}, {}
function UnitCastingInfo(unit)
    local c = activeCasts[unit]
    if c then return c.name, c.rank or "", c.display or c.name, c.icon, c.start*1000, c.finish*1000, c.trade, c.id, c.protected end
end
function UnitChannelInfo(unit)
    local c = activeChannels[unit]
    if c then return c.name, c.rank or "", c.display or c.name, c.icon, c.start*1000, c.finish*1000, c.trade, c.protected end
end
function UnitExists(unit) return units[unit] ~= nil end
function UnitIsPlayer(unit) return units[unit].class ~= nil end
function UnitIsConnected(unit) return not units[unit].offline end
function UnitIsGhost(unit) return units[unit].ghost end
function UnitIsDead(unit) return units[unit].dead end
function UnitHealth(unit)
    if unit == "targettarget" then targetOfTargetHealthQueries = (targetOfTargetHealthQueries or 0) + 1 end
    return units[unit].hp
end
function UnitHealthMax(unit) return units[unit].max end
function UnitPowerType(unit)
    assert((unit == "player" or unit == "target" or unit == "pet") and UnitExists(unit))
    return units[unit].powerType, units[unit].powerToken
end
function UnitPower(unit, powerType)
    assert((unit == "player" or unit == "target" or unit == "pet") and powerType == units[unit].powerType)
    return units[unit].power
end
function UnitPowerMax(unit, powerType)
    assert((unit == "player" or unit == "target" or unit == "pet") and powerType == units[unit].powerType)
    return units[unit].maxPower
end
function UnitClass(unit) return "class name", units[unit].class end
function UnitBuff() end
function UnitDebuff() end
function GetInventoryItemLink() end
function GetInventoryItemTexture() end
function GetInventoryItemCooldown() return 0, 0, 0 end
function GetItemSpell() end
function GetItemInfo() end
function GetContainerNumSlots() return 0 end
function GetContainerItemLink() end
function GetCursorInfo() end
function ClearCursor() end
function IsModifiedClick() return false end
function ChatEdit_GetActiveWindow() end
function HandleModifiedItemClick() end
function OpenAllBags() bagsOpened = true end
function InterfaceOptionsFrame_OpenToCategory(panel) InterfaceOptionsFrame:Show(); panel:Show() end
function GetItemGem() end
function time() return 1800000000 + math.floor(GetTime()) end
function UnitReaction(unit, reference) return units[unit].reaction end
function UnitPlayerControlled(unit) return units[unit].class ~= nil or units[unit].controlled end
function UnitIsTapped(unit) return units[unit].tapped end
function UnitIsTappedByPlayer(unit) return units[unit].tappedByPlayer end
function UnitIsTappedByAllThreatList(unit) return units[unit].tappedByAllThreatList end
function UnitIsUnit(a, b)
    assert(type(a) == "string" and type(b) == "string", "expected unit tokens")
    return units[a] and units[a] == units[b]
end
function UnitName(unit) return units[unit].name, units[unit].realm end
function UnitLevel(unit)
    assert(unit ~= "targettarget", "the target-of-target bar does not need a unit level")
    return units[unit].level or -1
end
function GetRaidTargetIndex(unit) return units[unit] and units[unit].raidMark end
function SetRaidTargetIconTexture(texture, index)
    assert(index >= 1 and index <= 8)
    local x, y = (index - 1) % 4 / 4, math.floor((index - 1) / 4) / 4
    texture:SetTexCoord(x, x + .25, y, y + .25)
end
function UnitCanAttack(_, unit) return units[unit].reaction <= 4 end
function UnitAffectingCombat(unit)
    if unit == "player" then return combat end
    return units[unit] and units[unit].combat
end
function UnitThreatSituation(unit, otherUnit)
    assert(otherUnit == nil, "frame threat feedback must not depend on the selected enemy")
    return units[unit] and units[unit].threatStatus
end
function UnitIsPVPFreeForAll(unit) return units[unit] and units[unit].ffa end
function UnitIsPVP(unit) return units[unit] and units[unit].pvp end
function UnitFactionGroup(unit) return units[unit] and units[unit].faction end
function UnitGUID(unit) return units[unit] and units[unit].guid end
function UnitInParty(unit) return units[unit] and units[unit].inParty end
function UnitInRaid(unit) return units[unit] and units[unit].raidIndex end
function GetReadyCheckStatus(unit) return units[unit] and units[unit].readyStatus end
function GetReadyCheckTimeLeft() return math.max(0, (group.readyUntil or now) - now) end
function IsPetAttackActive() return units.pet and units.pet.attacking end
function HasPetUI() return units.pet ~= nil, units.pet and units.pet.hunter end
function GetPetHappiness()
    local happiness = units.pet and units.pet.happiness
    if happiness then return happiness, ({75, 100, 125})[happiness], 0 end
end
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
    setShown(frame, UnitExists(frame:GetAttribute("unit")))
end
function UnregisterUnitWatch(frame) protected(frame); watches[frame] = nil end
local function updateUnitWatches()
    for frame in pairs(watches) do setShown(frame, UnitExists(frame:GetAttribute("unit"))) end
end
local function updateVisibility(frame, rule)
    local whenMounted, otherwise = rule:match("^%[vehicleui%]%s*(%a+)%s*;%s*(%a+)$")
    assert(whenMounted and otherwise, "unsupported visibility condition")
    setShown(frame, (vehicleUI and whenMounted or otherwise) == "show")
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
    setShown(PetFrame, UnitExists(PetFrame.unit))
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

DropDownList1 = object("Button")
DropDownList1.width, DropDownList1.height = 180, 240
DropDownList1:Hide()
UnitPopupFrames = {"PlayerFrameDropDown", "TargetFrameDropDown"}
local actionDistance = {TRADE = 2, INSPECT = 1}
function ToggleDropDownMenu(level, _, menu, anchor, x, y)
    if level and level ~= 1 then submenuAnchor = anchor; return end
    if DropDownList1:IsVisible() and UIDROPDOWNMENU_OPEN_MENU == menu then DropDownList1:Hide(); return end
    UIDROPDOWNMENU_OPEN_MENU = menu
    menu.initialize(menu)
    DropDownList1.anchor = anchor
    DropDownList1:SetScale(menuScale or 1)
    DropDownList1:ClearAllPoints()
    DropDownList1:SetPoint("TOPLEFT", anchor, "BOTTOMLEFT", x or 0, y or 0)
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
local petMenu = object("Frame", PetFrame, "UIDropDownMenuTemplate")
PetFrameDropDown = petMenu
petMenu.initialize = function(menu)
    if PetFrame.unit == "player" then UnitPopup_ShowMenu(menu, "SELF", "player")
    else UnitPopup_ShowMenu(menu, "PET", "pet") end
end
PetFrame.unit = "pet"
SecureUnitButton_OnLoad(PetFrame, "pet", function()
    ToggleDropDownMenu(1, nil, petMenu, "PetFrame", 44, 8)
end)
function methods:Click(button)
    if self.PreClick then self:PreClick(button) end
    local function performClick()
    if button == "LeftButton" then
        local unit = self:GetAttribute("unit")
        if self:GetAttribute("*type1") == "target" and UnitExists(unit) then selectedUnit = units[unit] end
        return
    end
    assert(button == "RightButton")
    local action = self:GetAttribute("*type2")
    if action == "menu" and spellTargeting then spellTargeting = false; return end
    if not UnitExists(self:GetAttribute("unit")) then return end
    if action == "click" then
        self:GetAttribute("*clickbutton2"):Click(button)
    elseif action == "menu" and self.menu then
        self:menu(self:GetAttribute("unit"), button)
    end
    end
    performClick()
    if self.PostClick then self:PostClick(button) end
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
function indicator(unit, x, y)
    local button = panel(unit)
    local function find(owner)
        for _, objects in ipairs({owner.regions, owner.children}) do
            for _, region in ipairs(objects) do
                local point, parent, relative, dx, dy = region:GetPoint()
                if point == "TOPLEFT" and parent == button and relative == "TOPLEFT" and dx == x and dy == y then
                    return region
                end
            end
        end
        for _, child in ipairs(owner.children) do
            local region = find(child)
            if region then return region end
        end
    end
    return find(button)
end
function playerResource()
    for _, frame in ipairs(frames) do
        if frame.kind == "Frame" and frame.parent == panel("player") then
            for _, fill in ipairs(frame.children) do
                if fill.kind == "StatusBar" then return frame, fill, frame.amount end
            end
        end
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
local function close(a, b) return math.abs(a - b) < 0.0001 end
function check_target_resource_layout(expectedWidth, showText)
    local target = panel("target")
    local bar, amount, level = target.resource, target.amount, target.level
    assert(bar, "the target panel needs a resource frame")
    local anchor, reference, relativeAnchor, x, y = bar:GetPoint()
    assert(bar:GetParent() == target and not bar.mouse and bar:IsVisible())
    assert(anchor == "TOP" and reference == target and relativeAnchor == "BOTTOM" and x == 0 and y == 5,
        "the centered resource bar must straddle the lower HP edge")
    assert(close(bar:GetWidth(), expectedWidth) and bar:GetHeight() == 10,
        "target resource width: expected " .. expectedWidth .. ", got " .. bar:GetWidth())
    assert(select(4, amount:GetPoint()) == 6 and select(4, level:GetPoint()) == -12,
        "HP keeps its anchor while level uses the mirrored twelve-unit inset")
    local left = (target:GetWidth() - bar:GetWidth()) / 2
    assert(left + 0.0001 >= 12 + amount:GetStringWidth()
        and left + 0.0001 >= 18 + level:GetStringWidth(), "the bar must clear both labels by six units")
    local textPoint, textOwner, textRelative, tx, ty = bar.amount:GetPoint()
    assert(textPoint == "BOTTOM" and textOwner == bar and textRelative == "BOTTOM" and tx == 0 and ty == 0)
    assert(bar.amount.font[1] == OwlStyle.media.healthFont
        and bar.amount.font[2] == 20 and bar.amount.font[3] == "OUTLINE")
    assert(bar.amount.color[1] == 1 and bar.amount.color[2] == 1 and bar.amount.color[3] == 1)
    assert(bar.amount:IsVisible() == showText)
    if showText then assert(bar.amount:GetStringWidth() <= bar:GetWidth()) end
end
local function check_bar_patches(layer, x, y, width, height, corner, r, g, b)
    local bar = panel("target").resource
    if layer == "ARTWORK" then
        local art = bar.fill
        assert(close(art.width, width) and art.fullWidth == bar:GetWidth() - 2)
        local area = 0
        for _, piece in ipairs(art) do
            if piece.shown then
                local _, parent, _, dx, dy = piece:GetPoint()
                assert(parent == bar and dx >= x and dx + piece.width <= x + width + .0001
                    and dy <= y and dy - piece.height >= y - height - .0001)
                assert(piece.color[1] == r/255 and piece.color[2] == g/255 and piece.color[3] == b/255)
                area = area + piece.width * piece.height
            end
        end
        assert(close(area, width * height), "resource progress must be clipped without stretching its caps")
        if width < art.fullWidth - corner then
            assert(not art[3].shown and not art[6].shown and not art[9].shown,
                "the internal resource edge must not draw a rounded trailing cap")
        end
        return
    end
    local u, v = {112, 116, 124, 128}, {0, 4, 12, 16}
    local cap = math.min(corner, width / 2)
    local widths, heights = {cap, width - 2 * cap, cap}, {corner, height - 2 * corner, corner}
    local count = 0
    for _, patch in ipairs(bar.regions) do
        if patch.kind == "Texture" and patch.layer == layer then
            local row, col = math.floor(count / 3) + 1, count % 3 + 1
            count = count + 1
            assert(patch.texture == "Interface\\AddOns\\OwlStyle\\Media\\Textures\\UnitFrameBar.tga",
                "resource artwork must reuse the shared alpha atlas")
            local u1, u2, v1, v2 = unpack(patch.texCoord)
            assert(u1 == u[col]/128 and u2 == u[col + 1]/128 and v1 == v[row]/128 and v2 == v[row + 1]/128)
            if widths[col] <= 0 then
                assert(not patch:IsVisible(), "zero-width patches must be hidden")
            else
                local point, parent, relativePoint, dx, dy = patch:GetPoint()
                local xOffsets, yOffsets = {0, cap, width - cap}, {0, corner, height - corner}
                assert(patch:IsVisible() and point == "TOPLEFT" and parent == bar and relativePoint == "TOPLEFT")
                assert(close(patch.width, widths[col]) and close(patch.height, heights[row])
                    and close(dx, x + xOffsets[col]) and close(dy, y - yOffsets[row]),
                    "the resource fill must preserve its corners and one-pixel border")
                assert(patch.color[1] == r/255 and patch.color[2] == g/255 and patch.color[3] == b/255)
            end
        end
    end
    assert(count == 9, "each resource layer needs nine reusable atlas patches")
end
function check_target_resource(text, fraction, r, g, b)
    local bar = panel("target").resource
    assert(bar and bar:IsVisible() and bar.amount.text == text, "the target resource must show the current amount")
    check_bar_patches("BORDER", 0, 0, bar:GetWidth(), 10, 2, 27, 16, 19)
    check_bar_patches("ARTWORK", 1, -1, (bar:GetWidth() - 2) * fraction, 8, 1, r, g, b)
    for _, region in ipairs(bar.regions) do
        assert(region.kind ~= "Texture" or region.layer == "BORDER" or region.layer == "ARTWORK",
            "the target resource must have only the track and fill")
    end
end
function check_target_resource_hidden()
    local bar = panel("target").resource
    assert(not bar:IsVisible() and bar.amount.text == "", "unavailable target power must hide and clear")
    for _, patch in ipairs(bar.fill) do
        assert(not patch.shown, "cleared target power must leave no active fill patches")
    end
end
function check_threat(percent, r, g, b)
    local target = panel("target")
    local gauge = target.threat
    local point, reference, relative, x, y = gauge:GetPoint()
    assert(gauge:IsVisible() and gauge:GetParent() == target and not gauge.mouse)
    assert(point == "TOP" and reference == target and relative == "BOTTOM" and x == 0 and y == -16
        and gauge:GetHeight() == 28, "the entire 28-pixel threat row must be centered below the target")
    assert(gauge.text:IsVisible() and gauge.text.text == percent .. "%")
    assert(gauge.text.font[1] == OwlStyle.media.healthFont
        and gauge.text.font[2] == 18 and gauge.text.font[3] == "OUTLINE")
    assert(gauge.text.color[1] == r/255 and gauge.text.color[2] == g/255 and gauge.text.color[3] == b/255,
        "both the number and percent sign must use the current threat color")
    local textPoint, textOwner, textRelative, tx, ty = gauge.text:GetPoint()
    assert(textPoint == "LEFT" and textOwner == gauge and textRelative == "LEFT" and tx == 32 and ty == 0)
    assert(close(gauge:GetWidth(), 32 + 36 * (fontWidthScale or 1)), "the row must reserve room for 100%")
    assert(gauge.glows and #gauge.glows > 0, "threat icon and number need a colored halo")
    local glowTextures = {}
    for _, glow in ipairs(gauge.glows) do
        assert(glow.textOuter and glow.textOuter.text == gauge.text.text,
            "threat digits need a wider outer halo beyond the dark outline")
        assert(glow.text.text == gauge.text.text and glow.text.color[1] == r/255
            and glow.text.color[2] == g/255 and glow.text.color[3] == b/255,
            "the percentage halo must use the current threat color")
        assert(glow.text.color[4] >= 0 and glow.text.color[4] <= 1
            and ((percent == 0 and glow.text.color[4] == 0) or (percent > 0 and glow.text.color[4] > 0)))
        assert(glow.textOuter.color[1] == r/255 and glow.textOuter.color[2] == g/255
            and glow.textOuter.color[3] == b/255 and glow.textOuter.color[4] <= glow.text.color[4])
        local _, _, _, ix, iy = glow.text:GetPoint()
        local _, _, _, ox, oy = glow.textOuter:GetPoint()
        local innerDistance = math.sqrt((ix - tx)^2 + iy^2)
        local outerDistance = math.sqrt((ox - tx)^2 + oy^2)
        assert(innerDistance > 1 and outerDistance > innerDistance,
            "text halo must extend past the outline with a wider outer falloff")
        if percent > 0 then
            assert(glow.text.color[4] > glow.face.color[4] and glow.textOuter.color[4] > 0,
                "the text halo must remain visible outside the white outlined glyph")
        else
            assert(glow.textOuter.color[4] == 0)
        end
        for _, texture in ipairs({glow.face, glow.needle}) do
            glowTextures[texture] = true
            assert(texture.blend == "ADD" and texture.color[1] == r/255
                and texture.color[2] == g/255 and texture.color[3] == b/255
                and texture.color[4] >= 0 and texture.color[4] <= glow.text.color[4],
                "icon and digits must share threat color with separate halo intensity")
        end
        for i = 1, 8 do assert(glow.needle.texCoord[i] == gauge.needle.texCoord[i]) end
    end
    local textureCount = 0
    for _, region in ipairs(gauge.regions) do
        if region.kind == "Texture" and not glowTextures[region] then
            textureCount = textureCount + 1
            local isShadow = region == gauge.faceShadow or region == gauge.needleShadow
            assert(isShadow or region == gauge.face or region == gauge.needle)
            local anchor, owner, relativeAnchor, rx, ry = region:GetPoint()
            assert(region:IsVisible() and region.texture == OwlStyle.media.unitFrameIcons
                and anchor == "LEFT" and owner == gauge and relativeAnchor == "LEFT" and rx == 0
                and ry == (isShadow and -6.25 or -5.25)
                and region.width == 28 and region.height == 28)
            if isShadow then
                assert(region.layer == "BORDER"
                    and region.color[1] == 27/255 and region.color[2] == 16/255 and region.color[3] == 19/255)
            else
                assert(region.color[1] == r/255 and region.color[2] == g/255 and region.color[3] == b/255)
            end
        end
    end
    assert(textureCount == 4, "the threat row needs exactly two contours and their two shadows")
    local face = gauge.face.texCoord
    assert(#face == 4 and face[1] == 0 and face[2] == 0.25 and face[3] == 0.75 and face[4] == 1)
    for i = 1, 4 do assert(gauge.faceShadow.texCoord[i] == face[i]) end
    local needle = gauge.needle.texCoord
    assert(#needle == 8, "the needle must rotate using the eight-coordinate setter")
    for i = 1, 8 do assert(gauge.needleShadow.texCoord[i] == needle[i]) end
    for i = 1, 8, 2 do
        assert(needle[i] >= 0.25 and needle[i] <= 0.5 and needle[i + 1] >= 0.75 and needle[i + 1] <= 1,
            "rotated coordinates must stay inside the needle's atlas cell")
    end
    local tipEdges = {
        [0] = {2, 4, 6, 8}, [50] = {2, 6, 4, 8}, [100] = {6, 8, 2, 4},
    }
    local edges = tipEdges[percent]
    if edges then
        local a, b, c, d = unpack(edges)
        assert(close(needle[a], needle[b]) and close(needle[c], needle[d])
            and needle[a] < .875 and needle[c] > .875, "the needle must point left/up/right at 0/50/100")
    end
end
function resize(height)
    UIParent.height = height
    if UIParent.OnSizeChanged then UIParent:OnSizeChanged(1200, height) end
end
local watchElapsed = 0
function advance_time(elapsed)
    now = now + elapsed
    watchElapsed = watchElapsed + elapsed
    if watchElapsed >= .2 then
        watchElapsed = 0
        updateUnitWatches()
    end
    for _, frame in ipairs(frames) do
        if frame.OnUpdate and frame:IsVisible() then frame:OnUpdate(elapsed) end
    end
end
function dispatch(event, ...)
    local petChanged = event == "PET_UI_UPDATE" or (event == "UNIT_PET" and (...) == "player")
    if event == "PLAYER_TARGET_CHANGED" then
        TargetFrame.shown = UnitExists("target")
    elseif petChanged then
        setShown(PetFrame, UnitExists(PetFrame.unit))
    end
    for _, frame in ipairs(frames) do
        if frame.events[event] then frame:OnEvent(event, ...) end
    end
    if event == "PLAYER_TARGET_CHANGED" or petChanged then updateUnitWatches() end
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


def check_rounded_status_bars():
    # Catches rectangular native fills, stale artwork after clearing and square combat overlays.
    lua = new_session()
    lua.execute(r"""
units.target = {hp = 100, max = 100, reaction = 2, power = 100, maxPower = 100, powerToken = "MANA"}
units.targettarget = {hp = 100, max = 100, reaction = 5}
units.pet = {hp = 100, max = 100, reaction = 5, power = 100, maxPower = 100, powerToken = "FOCUS"}
""")
    finish_loading(lua)
    lua.execute(r"""
local function check(fill, fraction)
    local owner = fill:GetParent()
    local expectedRadius = ({[30] = 4, [18] = 3, [8] = 2})[owner:GetHeight()]
    assert(expectedRadius and fill.artwork.radius == expectedRadius - 1,
        "HP and resource corners must scale from their own full height")
    assert(owner.regions[1].width == expectedRadius,
        "the outer HP/resource track must use the matching adaptive corner")
    assert(fill:GetStatusBarTexture().alpha == 0, "native rectangular progress must be invisible")
    assert(fill.artwork and #fill.artwork == 9, "status bars need reusable alpha-shaped progress")
    local left, right, visible = math.huge, -math.huge, 0
    for _, patch in ipairs(fill.artwork) do
        assert(patch.texture == OwlStyle.media.unitFrameBar and patch.layer == "ARTWORK")
        assert(patch.color[1] == fill.color[1] and patch.color[2] == fill.color[2]
            and patch.color[3] == fill.color[3], "painted progress must follow native colors")
        if patch.shown then
            local _, parent, _, x, y = patch:GetPoint()
            assert(parent == fill and x >= 0 and y <= 0 and patch.width > 0 and patch.height > 0)
            assert(-y + patch.height <= owner:GetHeight() - 2,
                "progress cannot escape the inset fill bounds")
            left, right, visible = math.min(left, x), math.max(right, x + patch.width), visible + 1
        end
    end
    assert(fill.value == fraction, "native numeric progress must remain intact")
    if fraction == 0 then
        assert(visible == 0, "zero and invalid values must clear every fill patch")
    else
        assert(left == 0 and math.abs(right - (owner:GetWidth() - 2) * fraction) < .0001)
        assert(fill.artwork[1].texCoord[1] == 112/128 and fill.artwork[1].texCoord[3] == 0,
            "the outermost fill corner must sample the alpha corner, never a square cap")
    end
    if fraction == .001 then
        assert(visible == 3 and not fill.artwork[2].shown and not fill.artwork[3].shown,
            "subpixel fills must crop only the leading silhouette without squeezing both caps")
    elseif fraction == .5 then
        assert(not fill.artwork[3].shown and not fill.artwork[6].shown and not fill.artwork[9].shown,
            "partial HP and resources must end in a straight internal cut")
    end
    local trackCount = 0
    for _, patch in ipairs(owner.regions) do
        if patch.kind == "Texture" then
            trackCount = trackCount + 1
            assert(patch.texture == OwlStyle.media.unitFrameBar,
                "rounded tracks cannot have an opaque rectangular backing")
        end
    end
    assert(trackCount == 9)
end
local frameCount = created_frame_count()
local regionCount = #panel("player").health.regions
combat = true
for _, fraction in ipairs({1, .5, .001, 0}) do
    for _, unit in ipairs({"player", "target", "pet", "targettarget"}) do
        units[unit].hp, units[unit].max = 100 * fraction, 100
        panel(unit).health:GetStatusBarTexture():SetAlpha(1)
        dispatch("UNIT_HEALTH", unit)
        check(panel(unit).health, fraction)
    end
    for _, unit in ipairs({"player", "pet"}) do
        units[unit].power, units[unit].maxPower = 100 * fraction, 100
        panel(unit).resource.fill:GetStatusBarTexture():SetAlpha(1)
        dispatch("UNIT_MANA", unit)
        check(panel(unit).resource.fill, fraction)
    end
end
for _, unit in ipairs({"player", "target", "pet", "targettarget"}) do
    units[unit].hp, units[unit].max = 50, 0/0
    dispatch("UNIT_HEALTH", unit)
    check(panel(unit).health, 0)
end
for _, unit in ipairs({"player", "pet"}) do
    local priorColor = panel(unit).resource.fill.color
    units[unit].maxPower = 0
    dispatch("UNIT_MANA", unit)
    check(panel(unit).resource.fill, 0)
    local color = panel(unit).resource.fill.color
    assert(color[1] == priorColor[1] and color[2] == priorColor[2] and color[3] == priorColor[3],
        "clearing resource progress must retain its native power color")
    units[unit].maxPower, units[unit].power = 100, 100
    dispatch("UNIT_MANA", unit)
    check(panel(unit).resource.fill, 1)
end
for _, unit in ipairs({"player", "pet"}) do
    units[unit].dead = true
    dispatch("UNIT_HEALTH", unit)
    check(panel(unit).health, 0)
    check(panel(unit).resource.fill, 0)
    units[unit].dead, units[unit].hp, units[unit].max = false, 100, 100
    dispatch("UNIT_HEALTH", unit)
    check(panel(unit).health, 1)
end
units.player.threatStatus, units.pet.combat = 3, true
dispatch("UNIT_THREAT_SITUATION_UPDATE", "player")
dispatch("UNIT_FLAGS", "pet")
for _, unit in ipairs({"player", "pet"}) do
    local feedback = panel(unit).combatFeedback
    assert(#feedback.edges == 9, "combat border must preserve rounded transparent corners")
    for _, edge in ipairs(feedback.edges) do
        assert(edge.texture == OwlStyle.media.unitFrameBar and edge.layer == "BORDER",
            "combat corners cannot be covered by white rectangular strips")
    end
    assert(feedback.inset and #feedback.inset == 9,
        "combat silhouette must keep empty HP dark instead of painting it with aggro color")
    local inset = feedback.inset
    assert(inset.width == panel(unit):GetWidth() - 2 and inset.height == panel(unit):GetHeight() - 2
        and inset.x == 1 and inset.y == -1 and inset.radius == (unit == "player" and 3 or 2))
    assert(feedback.edges.radius == (unit == "player" and 4 or 3),
        "combat border must match the height-dependent HP shape")
    for _, patch in ipairs(inset) do
        assert(patch.layer == "ARTWORK" and patch.texture == OwlStyle.media.unitFrameBar
            and patch.color[1] == 27/255 and patch.color[2] == 16/255 and patch.color[3] == 19/255
            and patch.color[4] == 1, "combat feedback must leave the empty inset opaque and dark")
    end
    for _, fraction in ipairs({.5, 0, 1}) do
        units[unit].hp = fraction * 100
        dispatch("UNIT_HEALTH", unit)
        check(panel(unit).health, fraction)
        assert(feedback:IsVisible() and inset[5]:IsVisible() and inset[5].color[1] == 27/255,
            "zero and partial HP during combat must keep the entire unfilled center dark")
    end
end
assert(created_frame_count() == frameCount and #panel("player").health.regions == regionCount,
    "all progress and combat updates must reuse artwork without modifying protected buttons")
""")


check_rounded_status_bars()


lua = new_session()
finish_loading(lua)
lua.execute(r"""
local frame, fill, label = playerResource()
assert(frame and fill and label, "a player resource bar and label must be created during setup")
local player = panel("player")
assert(frame:GetWidth() == 280 and frame:GetHeight() == 8 and not frame.mouse and not fill.mouse)
local point, parent, relative, x, y = frame:GetPoint()
assert(point == "TOP" and parent == player and relative == "TOP" and x == 300 and y == 0,
    "the resource bar must align with the upper HP edge at the screen midpoint")
local _, reference, anchor, offsetX, offsetY = fill:GetPoint()
assert(reference == frame and anchor == "TOPLEFT" and offsetX == 1 and offsetY == -1)
local _, reference, anchor, offsetX, offsetY = fill:GetPoint(2)
assert(reference == frame and anchor == "BOTTOMRIGHT" and offsetX == -1 and offsetY == 1)
local track = frame.regions[1]
assert(track.texture == OwlStyle.media.unitFrameBar and track:GetParent() == frame
    and track.color[1] == 27/255 and track.color[2] == 16/255 and track.color[3] == 19/255)
assert(label.font[1] == OwlStyle.media.healthFont and label.font[2] == 20 and label.font[3] == "OUTLINE")
point, parent, relative = label:GetPoint()
assert(point == "BOTTOM" and parent == frame and relative == "BOTTOM",
    "resource numbers must rise above the bar without extending below its lower edge")
assert(label.color[1] == 1 and label.color[2] == 1 and label.color[3] == 1)

local function check(text, fraction, r, g, b)
    assert(frame:IsVisible() and label.text == text and fill.value / fill.maximum == fraction,
        "visible resource must display its current amount and fill")
    assert(fill.color[1] == r/255 and fill.color[2] == g/255 and fill.color[3] == b/255,
        "resource fill must use the active power type's color")
end
local function checkHidden()
    assert(not frame:IsVisible() and label.text == "" and fill.value == 0,
        "unavailable resource must be hidden and cleared")
end
local unit = units.player
check("3.2k", 0.4, 79, 115, 161)
unit.power = 7200
dispatch("UNIT_MANA", "target")
dispatch("UNIT_MAXMANA", "pet")
dispatch("UNIT_DISPLAYPOWER", "vehicle")
check("3.2k", 0.4, 79, 115, 161)
dispatch("UNIT_MANA", "player")
check("7.2k", 0.9, 79, 115, 161)
unit.maxPower = 14400
dispatch("UNIT_MAXMANA", "player")
check("7.2k", 0.5, 79, 115, 161)

local frameCount = created_frame_count()
combat = true
for _, power in ipairs({
    {3, "ENERGY", 217, 196, 92}, {1, "RAGE", 199, 64, 64},
    {2, "FOCUS", 181, 110, 69}, {6, "RUNIC_POWER", 112, 181, 196},
}) do
    local powerType, token, r, g, b = unpack(power)
    unit.powerType, unit.powerToken, unit.power, unit.maxPower = powerType, token, 100, 100
    dispatch("UNIT_DISPLAYPOWER", "player")
    check("100", 1, r, g, b)
    unit.power = 0
    dispatch("UNIT_" .. token, "player")
    check("0", 0, r, g, b)
    unit.power, unit.maxPower = 50, 200
    dispatch("UNIT_MAX" .. token, "player")
    check("50", 0.25, r, g, b)
end
unit.power = nil
dispatch("UNIT_RUNIC_POWER", "player")
check("—", 0, 112, 181, 196)
for _, maximum in ipairs({0, -1, "200", 0/0, math.huge}) do
    unit.maxPower = maximum
    dispatch("UNIT_MAXRUNIC_POWER", "player")
    checkHidden()
end
unit.maxPower = nil
dispatch("UNIT_MAXRUNIC_POWER", "player")
checkHidden()
unit.power, unit.maxPower = 35, 100
dispatch("UNIT_MAXRUNIC_POWER", "player")
check("35", 0.35, 112, 181, 196)
unit.dead = true
dispatch("PLAYER_DEAD")
checkHidden()
unit.dead, unit.ghost = false, true
dispatch("PLAYER_ALIVE")
checkHidden()
unit.ghost = false
dispatch("PLAYER_UNGHOST")
check("35", 0.35, 112, 181, 196)
unit.offline = true
dispatch("UNIT_HEALTH", "player")
checkHidden()
unit.offline = false
units.player = nil
dispatch("UNIT_DISPLAYPOWER", "player")
checkHidden()
units.player = unit
dispatch("UNIT_DISPLAYPOWER", "player")
check("35", 0.35, 112, 181, 196)

setVehicleUI(true)
assert(not frame:IsVisible() and PlayerFrame:IsVisible(), "vehicle control must hide the custom resource in combat")
unit.power = 90
dispatch("UNIT_RUNIC_POWER", "player")
assert(not frame:IsVisible())
unit.power = 75
setVehicleUI(false)
dispatch("UNIT_EXITED_VEHICLE", "player")
check("75", 0.75, 112, 181, 196)
assert(created_frame_count() == frameCount, "the resource must reuse its frames during combat")
run_slash("config on")
check("75", 0.75, 112, 181, 196)
combat = false
dispatch("PLAYER_REGEN_ENABLED")
check("4.5k", 0.75, 79, 115, 161)
unit.powerType, unit.powerToken, unit.power = 3, "ENERGY", 92
dispatch("UNIT_DISPLAYPOWER", "player")
check("4.5k", 0.75, 79, 115, 161)
setVehicleUI(true)
assert(not frame:IsVisible(), "preview resource must stay hidden behind the vehicle fallback")
setVehicleUI(false)
check("4.5k", 0.75, 79, 115, 161)
run_slash("config off")
check("92", 0.92, 217, 196, 92)
""")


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
    assert(track:GetParent() == button and track.texture == OwlStyle.media.unitFrameBar)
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
assert(relative == PlayerFrame and point == "TOPLEFT" and relativePoint == "TOPLEFT" and x == 80 and y == -60,
    "stock pet keeps its placement for vehicle mode")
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
assert(health.text == "24.4k" and health.font[2] == 14)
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
assert(panel("player") == player and panel("target") == target)
""")
status = game.run_slash("")
check_status(status, False)
for command in ("/owlframes config", "/owlframes config on", "/owlframes config off"):
    assert command in status, status

check_status(game.run_slash("config"), True)
lua.execute(r"""
assert(panel("target"):IsVisible() and not panel("player").mouse and not panel("target").mouse)
local percent, health = label("player", "RIGHT", "TOPRIGHT"), label("player", "RIGHT", "BOTTOMRIGHT")
assert(percent.text == "81%" and health.text == "24.4k")
assert(label("target", "LEFT", "BOTTOMLEFT").text == "186.4k"
    and label("target", "LEFT", "TOPLEFT").text == "73%")
assert(label("player", "BOTTOMLEFT", "TOPLEFT").text == "Сова")
local target = panel("target")
assert(target.name.text ~= "" and target.ellipsis:IsVisible())
check_target_resource_layout(164, true)
check_target_resource("4.5k", .75, 79, 115, 161)
check_threat(67, 143, 150, 153)
fontWidthScale = 1.2
dispatch("CVAR_UPDATE", "UISCALE")
check_target_resource_layout(148, true)
check_threat(67, 143, 150, 153)
fontWidthScale = 1
dispatch("CVAR_UPDATE", "UISCALE")
check_target_resource_layout(164, true)
check_threat(67, 143, 150, 153)
for _, key in ipairs({"leader", "loot", "damage", "combat"}) do
    assert(panel("player").icons[key]:IsVisible(), "preview icon missing: " .. key)
end
assert(healthbar("player").color[1] == OwlStyle.colors.class.DRUID[1])
assert(healthbar("target").color[1] == OwlStyle.colors.reaction.hostile[1])
units.player.hp = 15000
dispatch("UNIT_HEALTH", "player")
assert(percent.text == "81%" and health.text == "24.4k", "preview does not consume live health")
""")
check_status(game.run_slash("config"), False)
lua.execute(r"""
assert(not panel("target"):IsVisible() and panel("player").mouse)
assert(panel("target").name.text == "" and not panel("target").threat:IsVisible())
check_target_resource_hidden()
assert(not panel("player").icons.leader:IsVisible() and not panel("player").icons.damage:IsVisible())
local percent, health = label("player", "RIGHT", "TOPRIGHT"), label("player", "RIGHT", "BOTTOMRIGHT")
local status = label("player", "CENTER")
assert(percent.text == "50%" and health.text == "15k")
units.player.hp, units.player.max = 11500, 25000
dispatch("UNIT_MAXHEALTH", "player")
assert(percent.text == "46%" and health.text == "11.5k")
units.player.max = 0
dispatch("UNIT_MAXHEALTH", "player")
assert(percent.text == "—" and health.text == "11.5k" and healthbar("player").value == 0)
units.player.max = nil
dispatch("UNIT_MAXHEALTH", "player")
assert(percent.text == "—" and health.text == "11.5k")
units.player.max = 25000
dispatch("UNIT_MAXHEALTH", "player")
assert(percent.text == "46%" and health.text == "11.5k")
units.player.dead = true
dispatch("PLAYER_DEAD")
assert(status.text == "Мёртв" and percent.text == "" and health.text == "")
units.player.dead, units.player.ghost = false, true
dispatch("PLAYER_ALIVE")
assert(status.text == "Призрак" and percent.text == "" and health.text == "")
units.player.ghost = false
dispatch("PLAYER_UNGHOST")
assert(status.text == "" and percent.text == "46%" and health.text == "11.5k")
units.player.offline = true
dispatch("UNIT_HEALTH", "player")
assert(status.text == "Не в сети" and percent.text == "" and health.text == "")
units.player.offline = false
dispatch("UNIT_HEALTH", "player")
assert(status.text == "" and percent.text == "46%" and health.text == "11.5k")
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
assert(target.resource and target.resource:GetFrameLevel() > healthbar("target"):GetFrameLevel(),
    "the target resource track must be above the HP fill")
for _, text in ipairs({amount, level}) do
    assert(text:GetParent():GetFrameLevel() > target.resource:GetFrameLevel(),
        "the HP and level labels must remain above the resource artwork")
end
units.target = {hp = 15000, max = 20000, name = string.rep("Ш", 25), level = 85, reaction = 2,
    powerType = 0, powerToken = "MANA", power = 4500, maxPower = 6000,
    threat = {status = 1, scaled = 67, raw = 147}}
local frameCount = created_frame_count()
local gaugeRegions, resourceRegions = {unpack(threat.regions)}, {unpack(target.resource.regions)}
combat = true
dispatch("PLAYER_TARGET_CHANGED")
assert(targetName.text == string.rep("Ш", 17) and ellipsis.text == "..." and ellipsis:IsVisible())
assert(targetName:GetStringWidth() + ellipsis:GetStringWidth() <= 196)
local _, _, _, nameX, nameY = targetName:GetPoint()
assert(nameX == -6 - ellipsis:GetStringWidth() and nameY == 3, "ellipsis has a fixed slot")
local _, _, _, slotX, slotY = ellipsis:GetPoint()
assert(slotX == -6 and slotY == 3)
assert(level.text == "lv |cffc7404085|r", "hostile level uses the red Wrath difficulty step")
check_threat(67, 217, 196, 92)
check_target_resource_layout(164, true)
check_target_resource("4.5k", .75, 79, 115, 161)
fontWidthScale = 1.6
dispatch("CVAR_UPDATE", "UISCALE")
check_target_resource_layout(116, true)
check_threat(67, 217, 196, 92)
units.target.level = 9
dispatch("UNIT_LEVEL", "target")
check_target_resource_layout(141.6, true)
units.target.hp, units.target.max = 312300000, 412400000
dispatch("UNIT_HEALTH", "target")
check_target_resource_layout(134.4, true)
local rowWidth = threat:GetWidth()
local previousGlow = -1
for value = 0, 100 do
    units.target.threat.scaled = value
    dispatch("UNIT_THREAT_SITUATION_UPDATE", "player")
    check_threat(value, 217, 196, 92)
    assert(threat:GetWidth() == rowWidth, "digit changes cannot move the gauge")
    local glow = threat.glows[1].face.color[4]
    assert(glow > previousGlow, "the threat halo must strengthen as the percentage rises")
    previousGlow = glow
end
units.target.hp, units.target.max = 15000, 20000
dispatch("UNIT_HEALTH", "target")
units.target.level = 85
dispatch("UNIT_LEVEL", "target")
fontWidthScale = 3.0
dispatch("CVAR_UPDATE", "UISCALE")
check_target_resource_layout(4, false)
fontWidthScale = 3.2
dispatch("CVAR_UPDATE", "UISCALE")
assert(not target.resource:IsVisible() and not target.resource.amount:IsVisible(),
    "the resource track must hide if it cannot clear HP and level")
fontWidthScale = 1.6
dispatch("DISPLAY_SIZE_CHANGED")
check_target_resource_layout(116, true)
check_target_resource("4.5k", .75, 79, 115, 161)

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
check_target_resource_layout(141.6, true)
units.target.level = -1
dispatch("UNIT_LEVEL", "target")
assert(level.text == "lv |cffc74040??|r")
check_target_resource_layout(116, true)
fontWidthScale = 1
dispatch("DISPLAY_SIZE_CHANGED")
units.target = {hp = 15000, max = 20000, name = "Хранитель", level = 83, reaction = 2,
    powerType = 3, powerToken = "ENERGY", power = 61, maxPower = 100,
    threat = {status = 1, scaled = 67}}
dispatch("PLAYER_TARGET_CHANGED")
assert(level.text:match("83|r$"))
check_target_resource_layout(164, true)
check_target_resource("61", .61, 217, 196, 92)
check_threat(67, 217, 196, 92)

units.target.threat = {status = 0, scaled = 63, raw = 200}
dispatch("UNIT_THREAT_SITUATION_UPDATE", "player")
check_threat(63, 143, 150, 153)
units.target.threat.scaled = 0
dispatch("UNIT_THREAT_SITUATION_UPDATE", "player")
check_threat(0, 143, 150, 153)
units.target.threat = {status = 2, scaled = 84}
dispatch("UNIT_THREAT_LIST_UPDATE", "target")
check_threat(84, 181, 110, 69)
units.target.level = 80
dispatch("UNIT_LEVEL", "target")
units.target.threat = {status = 3, scaled = 128}
dispatch("UNIT_THREAT_LIST_UPDATE", "target")
check_threat(100, 199, 64, 64)
for _, invalid in ipairs({-1, math.huge, 0/0, "84"}) do
    units.target.threat.scaled = invalid
    dispatch("UNIT_THREAT_LIST_UPDATE", "target")
    assert(not threat:IsVisible() and not threat.text:IsVisible() and threat.text.text == "")
    for _, glow in ipairs(threat.glows) do
        assert(glow.text.text == "" and glow.textOuter.text == "", "unknown threat must clear both text halos")
    end
end
units.target.threat.scaled = 100
dispatch("UNIT_THREAT_LIST_UPDATE", "target")
check_threat(100, 199, 64, 64)
units.target.threat.status = 4
dispatch("UNIT_THREAT_LIST_UPDATE", "target")
assert(not threat:IsVisible() and threat.text.text == "")
units.target.threat.status = 3
dispatch("UNIT_THREAT_LIST_UPDATE", "target")
check_threat(100, 199, 64, 64)
units.target.dead = true
dispatch("UNIT_HEALTH", "target")
assert(not threat:IsVisible() and threat.text.text == "")
check_target_resource_hidden()
units.target.dead = false
units.target.level = 84
units.target.reaction = 5
dispatch("UNIT_FACTION", "player")
assert(not threat:IsVisible() and level.text == "lv |cffd9c45c84|r")
check_target_resource("61", .61, 217, 196, 92)

units.target = {hp = 20, max = 30, class = "MAGE", level = 71, reaction = 2, realm = "Circle",
    name = string.rep("Ш", 25)}
dispatch("PLAYER_TARGET_CHANGED")
assert(targetName.text == units.target.name and targetName.font[2] < 14
    and targetName:GetStringWidth() + ellipsis:GetStringWidth() <= 196)
assert(select(4, targetName:GetPoint()) == nameX, "player targets keep the same right edge")
assert(not ellipsis:IsVisible() and not threat:IsVisible())
check_target_resource_hidden()
units.target.name = "Ник"
dispatch("UNIT_NAME_UPDATE", "target")
assert(targetName.text == "Ник" and targetName.font[2] == 14)
units.target = nil
dispatch("PLAYER_TARGET_CHANGED")
assert(targetName.text == "" and level.text == "" and not threat:IsVisible())
check_target_resource_hidden()
assert(created_frame_count() == frameCount, "combat updates must reuse the initialized frames")
assert(#threat.regions == #gaugeRegions and #target.resource.regions == #resourceRegions)
for index, region in ipairs(threat.regions) do assert(region == gaugeRegions[index]) end
for index, region in ipairs(target.resource.regions) do assert(region == resourceRegions[index]) end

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
        local expectedAtlas = (key == "leader" or key == "loot")
            and "Interface\\AddOns\\OwlStyle\\Media\\Icons\\UnitFrames32.tga" or atlas
        assert(texture.kind == "Texture" and texture.texture == expectedAtlas, key .. " must use its selected shared atlas")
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
local point, parent, relative = icons.damage:GetPoint()
assert(point == "TOPLEFT" and parent == player and relative == "TOPLEFT" and roleX == -7 and roleY == -21
    and icons.damage.width == 18 and icons.damage.height == 18 and levelX == 12,
    "the custom role silhouette must move to the selected slot while the level keeps its inset")
local _, _, _, targetLevelX = panel("target").level:GetPoint()
assert(levelX == -targetLevelX and levelX + playerLevel:GetStringWidth() < statusLeft,
    "player level must mirror the target edge inset and stay clear of centered statuses")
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
assert(target:IsVisible() and amount.text == "40k" and percent.text == "50%" and bar.value / bar.maximum == .5)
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
assert(amount.text == "2.5k" and percent.text == "25%")
expectColor(OwlStyle.colors.class.MAGE)
units.target.hp = 1500
dispatch("UNIT_HEALTH", "target")
assert(amount.text == "1.5k" and percent.text == "15%")
units.target.max = 20000
dispatch("UNIT_MAXHEALTH", "target")
assert(amount.text == "1.5k" and percent.text == "8%")
units.target.max = 0
dispatch("UNIT_MAXHEALTH", "target")
assert(amount.text == "1.5k" and percent.text == "—" and bar.value == 0)
units.target.max = nil
dispatch("UNIT_MAXHEALTH", "target")
assert(amount.text == "1.5k" and percent.text == "—" and bar.value == 0)
units.target.hp, units.target.max = nil, 20000
dispatch("UNIT_HEALTH", "target")
assert(amount.text == "—" and percent.text == "—" and bar.value == 0)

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
assert(center.text == "" and amount.text == "1k" and percent.text == "100%")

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
assert(target:IsVisible() and amount.text == "186.4k" and percent.text == "73%"
    and select(5, player:GetPoint()) == 300)
combat = true
assert(string.find(run_slash("config off"), "выключится после боя", 1, true))
assert(target:IsVisible() and amount.text == "186.4k" and percent.text == "73%")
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
DropDownList1:Hide()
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
local _, playerFill, playerAmount = playerResource()
advance_time(2)
assert(not threatQueries, "no threat API query without a target")
units.target = {hp = 15000, max = 20000, name = "Хранитель", level = 85, reaction = 2,
    powerType = 0, powerToken = "MANA", power = 1500, maxPower = 3000,
    threat = {status = 0, scaled = 67, raw = 80}}
combat = true
dispatch("PLAYER_TARGET_CHANGED")
local queries = threatQueries
assert(threat.text.text == "67%")
check_target_resource("1.5k", .5, 79, 115, 161)
units.player.power = 7200
units.target.power = 2250
dispatch("UNIT_MANA", "player")
assert(playerAmount.text == "7.2k" and playerFill.value == .9)
check_target_resource("1.5k", .5, 79, 115, 161)
units.player.power = 4000
dispatch("UNIT_MANA", "target")
check_target_resource("2.3k", .75, 79, 115, 161)
assert(playerAmount.text == "7.2k" and playerFill.value == .9)
local unit = units.target
for _, power in ipairs({
    {3, "ENERGY", 217, 196, 92}, {1, "RAGE", 199, 64, 64},
    {2, "FOCUS", 181, 110, 69}, {6, "RUNIC_POWER", 112, 181, 196},
    {4, "HAPPINESS", 79, 115, 161},
}) do
    local powerType, token, r, g, b = unpack(power)
    unit.powerType, unit.powerToken, unit.power, unit.maxPower = powerType, token, 100, 100
    dispatch("UNIT_DISPLAYPOWER", "target")
    check_target_resource("100", 1, r, g, b)
    unit.power = 0
    dispatch("UNIT_" .. token, "target")
    check_target_resource("0", 0, r, g, b)
    unit.power, unit.maxPower = 50, 200
    dispatch("UNIT_MAX" .. token, "target")
    check_target_resource("50", .25, r, g, b)
end
unit.power = nil
dispatch("UNIT_HAPPINESS", "target")
check_target_resource("—", 0, 79, 115, 161)
for _, maximum in ipairs({0, -1, "200", 0/0, math.huge}) do
    unit.maxPower = maximum
    dispatch("UNIT_MAXHAPPINESS", "target")
    check_target_resource_hidden()
end
unit.maxPower = nil
dispatch("UNIT_MAXHAPPINESS", "target")
check_target_resource_hidden()
unit.powerType, unit.powerToken, unit.power, unit.maxPower = 0, "MANA", 1500, 3000
dispatch("UNIT_DISPLAYPOWER", "target")
for _, status in ipairs({"ghost", "offline"}) do
    unit[status] = true
    dispatch("UNIT_HEALTH", "target")
    check_target_resource_hidden()
    assert(not threat:IsVisible() and threat.text.text == "")
    unit[status] = false
    dispatch("UNIT_MAXHEALTH", "target")
    check_target_resource("1.5k", .5, 79, 115, 161)
end
queries = threatQueries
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
check_threat(100, 199, 64, 64)
run_slash("config on")
queries = threatQueries
advance_time(3)
assert(threatQueries == queries and threat.text.text == "67%", "preview must not poll live threat")
check_threat(67, 143, 150, 153)
check_target_resource("4.5k", .75, 79, 115, 161)
units.target.power = 2500
dispatch("UNIT_MANA", "target")
check_target_resource("4.5k", .75, 79, 115, 161)
run_slash("config off")
assert(threat.text.text == "100%")
check_threat(100, 199, 64, 64)
check_target_resource("2.5k", 2500/3000, 79, 115, 161)
""")

lua = new_session()
finish_loading(lua)
lua.execute(r"""
local target, compact = panel("target"), panel("targettarget")
assert(compact, "setup must create a secure button for targettarget")
assert(compact:GetParent() == target and compact:GetWidth() == 140 and compact:GetHeight() == 18)
local point, parent, relative, x, y = compact:GetPoint()
assert(point == "TOPLEFT" and parent == target and relative == "TOPRIGHT" and x == 16 and y == 0,
    "the compact bar must share the main target's upper HP edge")
local health, name = healthbar("targettarget"), label("targettarget", "BOTTOMLEFT", "TOPLEFT")
for index, expected in ipairs({{"TOPLEFT", 1, -1}, {"BOTTOMRIGHT", -1, 1}}) do
    point, parent, relative, x, y = health:GetPoint(index)
    assert(point == expected[1] and parent == compact and relative == point and x == expected[2] and y == expected[3])
end
assert(name and name.font[1] == OwlStyle.media.healthFont and name.font[2] == 14 and name.font[3] == "OUTLINE")
assert(name.color[1] == 1 and name.color[2] == 1 and name.color[3] == 1)
assert(select(4, name:GetPoint()) == 4 and select(5, name:GetPoint()) == 3)
local mark
for _, frame in ipairs({compact, unpack(compact.children)}) do
    for _, region in ipairs(frame.regions) do
        if region.texture == "Interface\\TargetingFrame\\UI-RaidTargetingIcons" then mark = region end
    end
end
assert(mark and mark:GetWidth() == 22 and mark:GetHeight() == 22)
assert(mark:GetParent():GetFrameLevel() > health:GetFrameLevel() and mark.layer == "OVERLAY",
    "the raid mark must draw above the HP fill")
point, parent, relative, x, y = mark:GetPoint()
assert(point == "TOPLEFT" and parent == compact and relative == "TOPLEFT" and x == 59 and y == -7)
assert(not compact:IsVisible() and not mark.shown and name.text == "" and health.value == 0)

local unit = {name = string.rep("Ш", 12), hp = 750, max = 1000, reaction = 2, raidMark = 1}
units.target = {name = "Хранитель", hp = 14000, max = 20000, reaction = 2, target = unit}
dispatch("PLAYER_TARGET_CHANGED")
assert(compact:IsVisible() and name.text == unit.name and name:GetStringWidth() == 132,
    "an NPC name that just fits must keep all its letters")
assert(health.value == .75 and health.color[1] == 199/255 and health.color[2] == 64/255 and health.color[3] == 64/255)
assert(not compact.resource and not compact.threat and not compact.icons)
for _, frame in ipairs({compact, unpack(compact.children)}) do
    for _, region in ipairs(frame.regions) do
        assert(region.kind ~= "FontString" or not region:IsVisible() or region == name,
            "only the name may be shown as text on the compact bar")
    end
end
unit.name = string.rep("Ш", 30)
dispatch("UNIT_NAME_UPDATE", "targettarget")
assert(name.text == string.rep("Ш", 11) .. "..." and name:GetStringWidth() <= 132,
    "a long NPC name must end at a complete character, with all three dots inside the inset")
local literalName = string.rep("Ш", 12)
unit.name, unit.class, unit.realm = literalName, "MAGE", "Circle"
dispatch("UNIT_TARGET", "target")
assert(name.text == literalName and health.color[1] == 112/255 and health.color[2] == 181/255
    and health.color[3] == 196/255)
fontWidthScale = 1.15
dispatch("DISPLAY_SIZE_CHANGED")
assert(name.text == literalName and name.font[2] < 14 and name:GetStringWidth() <= 132,
    "a player must retain their entire nickname, without a realm suffix, when the font metrics change")

unit.hp = 400
dispatch("UNIT_HEALTH", "targettarget")
assert(health.value == .4)
unit.max = 800
dispatch("UNIT_MAXHEALTH", "targettarget")
assert(health.value == .5)
unit.class, unit.reaction = nil, 5
dispatch("UNIT_FACTION", "targettarget")
assert(health.color[1] == 74/255 and health.color[2] == 173/255 and health.color[3] == 74/255)
unit.reaction = 4
units.party1 = unit
dispatch("UNIT_FACTION", "party1")
assert(health.color[1] == 217/255 and health.color[2] == 196/255 and health.color[3] == 92/255)
for _, status in ipairs({"dead", "ghost", "offline"}) do
    unit[status] = true
    dispatch("UNIT_HEALTH", "targettarget")
    assert(compact:IsVisible() and health.value == 0 and name.text ~= "" and mark:IsVisible())
    unit[status] = false
    dispatch("UNIT_HEALTH", "targettarget")
    assert(health.value == .5)
end
for _, maximum in ipairs({0, -1, "800", 0/0, math.huge}) do
    unit.max = maximum
    dispatch("UNIT_MAXHEALTH", "targettarget")
    assert(health.value == 0)
end
unit.max = nil
dispatch("UNIT_MAXHEALTH", "targettarget")
assert(health.value == 0)
for i, coords in ipairs({{0, 0}, {.25, 0}, {.5, 0}, {.75, 0}, {0, .25}, {.25, .25}, {.5, .25}, {.75, .25}}) do
    unit.raidMark = i
    dispatch("RAID_TARGET_UPDATE")
    assert(mark:IsVisible() and mark.texCoord[1] == coords[1] and mark.texCoord[2] == coords[1] + .25
        and mark.texCoord[3] == coords[2] and mark.texCoord[4] == coords[2] + .25)
end
unit.raidMark = 0
dispatch("RAID_TARGET_UPDATE")
assert(not mark.shown)
unit.raidMark = 8
dispatch("RAID_TARGET_UPDATE")
assert(mark:IsVisible() and mark.texCoord[1] == .75 and mark.texCoord[3] == .25)
unit.raidMark = nil
dispatch("RAID_TARGET_UPDATE")
assert(not mark.shown)
""")

lua = new_session()
finish_loading(lua)
lua.execute(r"""
local compact = panel("targettarget")
assert(compact, "setup must create the target-of-target button for live and preview use")
local target, health, name = panel("target"), healthbar("targettarget"), compact.name
local frameCount = created_frame_count()
units.target = {name = "Первый", hp = 200, max = 400, reaction = 2}
combat = true
dispatch("PLAYER_TARGET_CHANGED")
assert(target:IsVisible() and not compact:IsVisible())
local unit = {name = "Появился", hp = 250, max = 500, reaction = 5, raidMark = 3}
units.target.target = unit
advance_time(.2)
assert(compact:IsVisible() and name.text == unit.name and health.value == .5,
    "the secure watch and data poll must work when the compound unit appears in combat without an event")
compact:OnEnter()
assert(GameTooltip:IsOwned(compact) and GameTooltip.unit == "targettarget")
assert(compact.mouse and compact.clicks[1] == "LeftButtonUp")
compact:Click("LeftButton")
assert(selectedUnit == unit, "a left click in combat must select the compound unit")
assert(not compact.clicks[2] and not compact.menu and not compact:GetAttribute("*clickbutton2"))

unit.hp = 500
advance_time(.1)
assert(health.value == .5)
advance_time(.1)
assert(health.value == 1, "HP must change after .2 seconds even without a UNIT_HEALTH event")
units.target.target = {name = "Смена", hp = 200, max = 500, reaction = 2}
dispatch("UNIT_TARGET", "target")
assert(name.text == "Смена" and health.value == .4 and not compact.raidMark.shown)
units.target.target = nil
advance_time(.2)
assert(not compact:IsVisible() and not GameTooltip:IsOwned(compact))
assert(name.text == "" and health.value == 0 and not compact.raidMark.shown,
    "disappearance must clear all data and dismiss the tooltip")

units.target = {name = "Другой", hp = 600, max = 1000, reaction = 2, target = unit}
dispatch("PLAYER_TARGET_CHANGED")
assert(compact:IsVisible() and name.text == unit.name and compact.raidMark:IsVisible())
UIParent:Hide()
local queries = targetOfTargetHealthQueries
advance_time(.4)
assert(targetOfTargetHealthQueries == queries, "the live poll stops when the main target is hidden")
UIParent:Show()
run_slash("config on")
assert(compact:IsVisible() and compact.mouse and name.text == unit.name, "combat must defer preview")
units.target = nil
dispatch("PLAYER_TARGET_CHANGED")
assert(not compact:IsVisible() and name.text == "" and health.value == 0 and not compact.raidMark.shown)

combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(compact:IsVisible() and not compact.mouse and compact.raidMark:IsVisible())
assert(name.text ~= "" and health.value > 0 and health.value <= 1)
local demoName, demoFraction = name.text, health.value
units.target = {name = "Живая цель", hp = 700, max = 900, reaction = 4, target = unit}
queries = targetOfTargetHealthQueries
dispatch("PLAYER_TARGET_CHANGED")
dispatch("UNIT_TARGET", "target")
dispatch("RAID_TARGET_UPDATE")
advance_time(.4)
assert(name.text == demoName and health.value == demoFraction and targetOfTargetHealthQueries == queries)
combat = true
run_slash("config off")
assert(compact:IsVisible() and not compact.mouse and name.text == demoName)
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(compact:IsVisible() and compact.mouse and name.text == unit.name and health.value == 1)
assert(compact.raidMark:IsVisible() and compact.raidMark.texCoord[1] == .5 and compact.raidMark.texCoord[3] == 0)
compact:Click("LeftButton")
assert(selectedUnit == unit)
units.target.target = nil
advance_time(.2)
assert(not compact:IsVisible() and name.text == "" and health.value == 0 and not compact.raidMark.shown)
assert(created_frame_count() == frameCount and panel("targettarget") == compact
    and healthbar("targettarget") == health, "live data and preview must reuse the original frame and artwork")
""")

lua = new_session()
lua.execute('PetFrame:SetParent(UIParent)')
finish_loading(lua)
lua.execute(r"""
local pet, player = panel("pet"), panel("player")
assert(pet, "setup must create the secure pet button")
assert(PetFrame:GetParent() == PlayerFrame:GetParent() and not PetFrame:IsVisible(),
    "native pet replacement must work with a preexisting alternate parent")
assert(select(2, PetFrame:GetPoint()) == PlayerFrame, "reparenting must preserve the native anchor")
assert(not pet:IsVisible(), "live view has no pet without a pet unit")
local health, name, amount, mark = healthbar("pet"), pet.name, pet.amount, pet.raidMark
local resource = pet.resource
local frameCount = created_frame_count()
local function checkCleared()
    assert(name.text == "" and amount.text == "" and health.value == 0 and not mark.shown)
    assert(not resource.shown and resource.amount.text == ""
        and resource.fill.value == 0, "disappearance must leave no stale resource")
end
checkCleared()

combat = true
units.pet = {name = "Рысь", hp = 7500, max = 10000, reaction = 5, raidMark = 4,
    powerType = 2, powerToken = "FOCUS", power = 45, maxPower = 100}
advance_time(.2)
assert(pet:IsVisible() and name.text == "Рысь" and amount.text == "7.5k" and health.value == .75,
    "OnShow must load data when the secure watch shows the pet before any event")
assert(mark:IsVisible() and resource:IsVisible() and resource.amount.text == "45")
assert(not PetFrame:IsVisible(), "the stock pet must be hidden in normal play")
assert(pet.mouse and pet.clicks[1] == "LeftButtonUp" and pet.clicks[2] == "RightButtonUp")
pet:Click("LeftButton")
assert(selectedUnit == units.pet)
rightClick(pet)
assert(openMenuUnit == "pet" and DropDownList1.anchor == "PetFrame")
spellTargeting = true
rightClick(pet)
assert(not spellTargeting, "the native right click must cancel pending spell targeting")
pet:OnEnter()
assert(GameTooltip:IsOwned(pet) and GameTooltip.unit == "pet")

setVehicleUI(true)
assert(not pet:IsVisible() and not player:IsVisible() and PetFrame:IsVisible() and PetFrame.unit == "player")
assert(not GameTooltip:IsOwned(pet))
DropDownList1:Hide()
rightClick(PetFrame)
assert(openMenuUnit == "player")
units.pet.hp = 1000
setVehicleUI(false)
assert(pet:IsVisible() and not PetFrame:IsVisible() and amount.text == "1k",
    "leaving the vehicle must refresh the visible live pet")
units.pet = {name = "Ворон", hp = 500, max = 500, reaction = 5, powerType = 0, powerToken = "MANA"}
dispatch("UNIT_PET", "player")
assert(pet:IsVisible() and name.text == "Ворон" and amount.text == "500"
    and not mark.shown and not resource.shown, "pet replacement must clear the previous mark and resource")

run_slash("config on")
assert(pet:IsVisible() and pet.mouse and name.text == "Ворон", "combat must defer preview")
units.pet = nil
dispatch("PET_UI_UPDATE")
assert(not pet:IsVisible())
checkCleared()
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(pet:IsVisible() and not pet.mouse and name.text ~= "" and health.value > 0
    and mark:IsVisible() and resource:IsVisible())
local demoName, demoFraction = name.text, health.value
units.pet = {name = "Охотник", hp = 250, max = 500, reaction = 5}
dispatch("UNIT_PET", "player")
dispatch("UNIT_HEALTH", "pet")
dispatch("RAID_TARGET_UPDATE")
assert(name.text == demoName and health.value == demoFraction and mark:IsVisible())
combat = true
run_slash("config off")
assert(pet:IsVisible() and not pet.mouse and name.text == demoName)
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(pet:IsVisible() and pet.mouse and name.text == "Охотник" and health.value == .5
    and not mark.shown and not resource.shown)
DropDownList1:Hide()
rightClick(pet)
assert(openMenuUnit == "pet")
units.pet = nil
advance_time(.2)
assert(not pet:IsVisible())
checkCleared()
assert(created_frame_count() == frameCount and panel("pet") == pet and healthbar("pet") == health)
""")

lua = new_session()
finish_loading(lua)
lua.execute(r"""
local pet = panel("pet")
assert(pet, "setup must create the secure pet button")
local point, parent, relative, x, y = pet:GetPoint()
assert(pet:GetParent() == panel("player") and pet:GetWidth() == 140 and pet:GetHeight() == 18)
assert(point == "TOPRIGHT" and parent == panel("player") and relative == "TOPLEFT" and x == -16 and y == 0)
local health, name, amount, mark = healthbar("pet"), pet.name, pet.amount, pet.raidMark
local resource = pet.resource
for index, expected in ipairs({{"TOPLEFT", 1, -1}, {"BOTTOMRIGHT", -1, 1}}) do
    point, parent, relative, x, y = health:GetPoint(index)
    assert(point == expected[1] and parent == pet and relative == point and x == expected[2] and y == expected[3])
    point, parent, relative, x, y = resource.fill:GetPoint(index)
    assert(point == expected[1] and parent == resource and relative == point and x == expected[2] and y == expected[3])
end
local function checkLabel(text, size, anchor, owner, relativeAnchor, inset, offset)
    assert(text.font[1] == OwlStyle.media.healthFont and text.font[2] == size and text.font[3] == "OUTLINE")
    assert(text.color[1] == 1 and text.color[2] == 1 and text.color[3] == 1)
    local point, parent, relative, x, y = text:GetPoint()
    assert(point == anchor and parent == owner and relative == relativeAnchor and x == inset and y == offset)
end
checkLabel(name, 14, "BOTTOMRIGHT", pet, "TOPRIGHT", -4, 3)
checkLabel(amount, 12, "LEFT", pet, "TOPLEFT", 4, 0)
local layer = mark:GetParent()
assert(mark.layer == "OVERLAY" and mark:GetWidth() == 22 and mark:GetHeight() == 22)
assert(layer:GetParent() == pet and not layer.mouse
    and layer:GetFrameLevel() > health:GetFrameLevel()
    and layer:GetFrameLevel() > resource.fill:GetFrameLevel(),
    "pet raid marker must render over both HP and resource fills")
assert(mark.texture == "Interface\\TargetingFrame\\UI-RaidTargetingIcons")
point, parent, relative, x, y = mark:GetPoint()
assert(point == "TOPLEFT" and parent == pet and relative == "TOPLEFT" and x == 56 and y == 10)
point, parent, relative, x, y = resource:GetPoint()
assert(point == "TOPLEFT" and parent == pet and relative == "BOTTOMLEFT" and x == 0 and y == 0)
assert(resource:GetWidth() == pet:GetWidth() * .7 and resource:GetHeight() == 8
    and resource:GetParent() == pet and not resource.mouse)
checkLabel(resource.amount, 12, "BOTTOMLEFT", resource, "BOTTOMLEFT", 4, 0)
assert(not resource.percent, "pet resource must display only its current amount")

local unit = {name = string.rep("Ш", 12), hp = 1500, max = 3000, reaction = 5,
    powerType = 2, powerToken = "FOCUS", power = 45, maxPower = 100}
units.pet = unit
dispatch("UNIT_PET", "player")
assert(pet:IsVisible() and name.text == unit.name and name:GetStringWidth() == 132)
assert(amount.text == "1.5k" and health.value == .5)
assert(health.color[1] == 74/255 and health.color[2] == 173/255 and health.color[3] == 74/255)
for _, frame in ipairs({pet, unpack(pet.children)}) do
    for _, region in ipairs(frame.regions) do
        assert(region.kind ~= "FontString" or not region:IsVisible() or region == name or region == amount,
            "only name and current HP may be shown over the health bar")
    end
end
assert(not pet.threat and not pet.icons)
units.focus = unit
unit.name = string.rep("Ш", 32)
dispatch("UNIT_NAME_UPDATE", "focus")
assert(name.text == string.rep("Ш", 11) .. "..." and name:GetStringWidth() <= 132)
fontWidthScale = 1.15
dispatch("DISPLAY_SIZE_CHANGED")
assert(name:GetStringWidth() <= 132, "pet names must fit after font metrics change")

local function checkResource(text, fraction, r, g, b)
    assert(resource:IsVisible() and resource.amount.text == text and not resource.percent)
    assert(resource.fill.value == fraction and resource.fill.color[1] == r/255
        and resource.fill.color[2] == g/255 and resource.fill.color[3] == b/255)
end
checkResource("45", .45, 181, 110, 69)
unit.power = 0
dispatch("UNIT_FOCUS", "focus")
checkResource("0", 0, 181, 110, 69)
unit.powerType, unit.powerToken, unit.power, unit.maxPower = 0, "MANA", 4000, 8000
dispatch("UNIT_DISPLAYPOWER", "pet")
checkResource("4k", .5, 79, 115, 161)
unit.maxPower = 16000
dispatch("UNIT_MAXMANA", "pet")
checkResource("4k", .25, 79, 115, 161)
unit.power = nil
dispatch("UNIT_MANA", "pet")
checkResource("—", 0, 79, 115, 161)
for _, maximum in ipairs({0, -1, "200", 0/0, math.huge}) do
    unit.maxPower = maximum
    dispatch("UNIT_MAXMANA", "pet")
    assert(not resource.shown and resource.amount.text == "" and resource.fill.value == 0)
end
unit.power, unit.maxPower = 4000, 8000
dispatch("UNIT_MAXMANA", "pet")
checkResource("4k", .5, 79, 115, 161)
for _, status in ipairs({"dead", "ghost", "offline"}) do
    unit[status] = true
    dispatch("UNIT_HEALTH", "pet")
    assert(pet:IsVisible() and amount.text == "" and health.value == 0 and not resource.shown)
    unit[status] = false
    dispatch("UNIT_HEALTH", "pet")
    checkResource("4k", .5, 79, 115, 161)
end
unit.hp = nil
dispatch("UNIT_HEALTH", "focus")
assert(amount.text == "—" and health.value == 0)
unit.hp, unit.max = 1500, 0
dispatch("UNIT_MAXHEALTH", "pet")
assert(amount.text == "1.5k" and health.value == 0)
unit.hp, unit.max = 0, 3000
dispatch("UNIT_HEALTH", "pet")
assert(amount.text == "0" and health.value == 0)
unit.raidMark = 8
dispatch("RAID_TARGET_UPDATE")
assert(mark:IsVisible() and mark.texCoord[1] == .75 and mark.texCoord[3] == .25)
assert(name.text == "ШШШ..." and name:GetStringWidth() <= 54,
    "a long right-aligned name must fit to the right of the overlapping pet mark")
unit.raidMark = 0
dispatch("RAID_TARGET_UPDATE")
assert(not mark.shown and mark.index == nil)
assert(name.text == string.rep("Ш", 9) .. "..." and name:GetStringWidth() <= 132,
    "removing the mark must restore the full width of the same name")
""")

def check_main_raid_marks():
    lua = new_session()
    finish_loading(lua)
    lua.execute(r"""
local player, target = panel("player"), panel("target")
local playerMark, targetMark = player.raidMark, target.raidMark
assert(playerMark and targetMark, "main panels need raid marks in their selected slots")
local point, parent, relative, px, py = playerMark:GetPoint()
local targetPoint, targetParent, targetRelative, tx, ty = targetMark:GetPoint()
assert(point == "CENTER" and parent == player and relative == "BOTTOM"
    and targetPoint == "CENTER" and targetParent == target and targetRelative == "BOTTOM"
    and px == -61 and tx == 61 and py == 0 and ty == 0,
    "main raid marks must mirror each other with their exact centers on the bottom HP edge")
local atlas = "Interface\\TargetingFrame\\UI-RaidTargetingIcons"
local _, resourceFill = playerResource()
for _, entry in ipairs({{playerMark, player, resourceFill}, {targetMark, target, target.level:GetParent()}}) do
    local mark, button, top = unpack(entry)
    local layer = mark:GetParent()
    assert(mark.texture == atlas and mark.layer == "OVERLAY" and mark.width == 28 and mark.height == 28)
    assert(layer:GetParent() == button and not layer.mouse and layer:GetFrameLevel() > top:GetFrameLevel())
    assert(not mark.shown)
end
local frames = created_frame_count()
local textureCounts = {#playerMark.parent.regions, #targetMark.parent.regions}
combat = true
units.player.raidMark = 4
dispatch("RAID_TARGET_UPDATE")
assert(playerMark:IsVisible() and playerMark.texCoord[1] == .75 and playerMark.texCoord[3] == 0
    and not targetMark.shown, "the player mark must update without a target in combat")
units.target = {hp = 100, max = 100, reaction = 2, raidMark = 6}
advance_time(.2)
assert(target:IsVisible() and targetMark:IsVisible() and targetMark.texCoord[1] == .25
    and targetMark.texCoord[3] == .25, "the target mark must load on its first secure show")
units.target = {hp = 100, max = 100, reaction = 2}
dispatch("PLAYER_TARGET_CHANGED")
assert(not targetMark.shown and playerMark:IsVisible())
units.target.raidMark = 2
dispatch("RAID_TARGET_UPDATE")
assert(targetMark:IsVisible() and targetMark.texCoord[1] == .25 and targetMark.texCoord[3] == 0)
units.target = nil
advance_time(.2)
assert(not targetMark.shown, "the old mark must clear when the secure watch hides an absent target")
units.player.raidMark = nil
dispatch("RAID_TARGET_UPDATE")
assert(not playerMark.shown and not targetMark.shown)
assert(created_frame_count() == frames and #playerMark.parent.regions == textureCounts[1]
    and #targetMark.parent.regions == textureCounts[2], "marker changes must reuse the original frames and textures")
""")


def check_player_pvp():
    lua = new_session()
    finish_loading(lua)
    lua.execute(r"""
local pvp = indicator("player", -10, 5)
assert(pvp and pvp.width == 22 and pvp.height == 22 and not pvp.mouse,
    "the player needs a noninteractive PvP slot at the selected position")
local texture = pvp.regions[1]
assert(texture and pvp:GetFrameLevel() > healthbar("player"):GetFrameLevel())
local function checkIcon(suffix, width, height, u1, u2, v1, v2)
    assert(texture:IsVisible() and texture.texture == "Interface\\TargetingFrame\\UI-PVP-" .. suffix)
    local point, parent, relative, x, y = texture:GetPoint()
    assert(point == "CENTER" and parent == pvp and relative == "CENTER" and x == 0 and y == 0)
    assert(math.abs(texture.width - width) < .001 and math.abs(texture.height - height) < .001)
    assert(texture.texCoord[1] == u1 and texture.texCoord[2] == u2 and texture.texCoord[3] == v1
        and texture.texCoord[4] == v2, "native artwork must use its visible bounds")
end
units.player.faction = "Alliance"
dispatch("UNIT_FACTION", "player")
assert(not texture:IsVisible() and not texture.texture, "faction alone must not show a PvP icon")
units.player.pvp = true
dispatch("UNIT_FACTION", "player")
checkIcon("Alliance", 14.666667, 22, 7/64, 33/64, 2/64, 41/64)
units.player.faction = "Horde"
dispatch("UNIT_FACTION", "player")
checkIcon("Horde", 22, 22, 1/64, 39/64, 1/64, 39/64)
units.player.ffa = true
dispatch("PLAYER_FLAGS_CHANGED", "player")
checkIcon("FFA", 13.95122, 22, 7/64, 33/64, 0, 41/64)
units.player.pvp = false
dispatch("UNIT_FACTION", "player")
assert(texture:IsVisible(), "the free-for-all flag applies independently")
units.player.ffa = false
dispatch("UNIT_FACTION", "player")
assert(not texture:IsVisible() and not texture.texture)
units.player.pvp, units.player.faction = true, "Neutral"
dispatch("UNIT_FACTION", "player")
assert(not texture:IsVisible(), "unknown faction cannot resolve to a stock PvP texture")
units.player = nil
dispatch("UNIT_FACTION", "player")
assert(not texture:IsVisible() and not texture.texture)
""")


def check_ready_check():
    lua = new_session()
    lua.execute(r"""
group.party, group.readyUntil = 2, 20
units.player.guid, units.player.readyStatus = "self", "ready"
partyMember = {guid = "member", class = "MAGE", hp = 100, max = 100, reaction = 5,
    readyStatus = "waiting", inParty = true}
units.target = partyMember
""")
    finish_loading(lua)
    lua.execute(r"""
local playerReady, targetReady = indicator("player", 124, 21), indicator("target", 68, 16)
assert(playerReady and targetReady, "ready-check art must occupy the selected slots after reload")
for _, icon in ipairs({playerReady, targetReady}) do assert(icon.width == 32 and icon.height == 32) end
local function checkReady(icon, suffix)
    assert(icon:IsVisible() and icon.texture == "Interface\\RaidFrame\\ReadyCheck-" .. suffix)
end
checkReady(playerReady, "Ready")
checkReady(targetReady, "Waiting")
combat = true
partyMember.readyStatus = "notready"
dispatch("READY_CHECK_CONFIRM", "party1", 0)
checkReady(targetReady, "NotReady")
partyMember.offline = true
dispatch("UNIT_HEALTH", "target")
assert(not targetReady.shown)
partyMember.offline = false
dispatch("READY_CHECK_CONFIRM", "party1", 0)
checkReady(targetReady, "NotReady")
units.target = {guid = "stranger", class = "MAGE", hp = 100, max = 100, reaction = 5, readyStatus = "ready"}
dispatch("PLAYER_TARGET_CHANGED")
assert(not targetReady.shown, "ready status only applies to the selected player in our group")
units.target.class, units.target.inParty = nil, true
dispatch("PLAYER_TARGET_CHANGED")
assert(not targetReady.shown, "non-player units cannot display a ready status")
units.target = units.player
dispatch("PLAYER_TARGET_CHANGED")
checkReady(targetReady, "Ready")
group.party, group.raid = 0, 3
partyMember.inParty, partyMember.raidIndex = false, 2
units.target = partyMember
dispatch("PLAYER_TARGET_CHANGED")
checkReady(targetReady, "NotReady")
units.player.readyStatus, partyMember.readyStatus = "waiting", "ready"
dispatch("READY_CHECK_CONFIRM", "raid2", 1)
group.readyUntil, units.player.readyStatus, partyMember.readyStatus = 0, nil, nil
dispatch("READY_CHECK_FINISHED", true)
checkReady(playerReady, "NotReady")
checkReady(targetReady, "Ready")
units.target = {guid = "replacement", class = "MAGE", hp = 100, max = 100, reaction = 5, raidIndex = 3}
dispatch("PLAYER_TARGET_CHANGED")
assert(not targetReady.shown, "an eligible replacement cannot inherit the prior target's result")
units.target = nil
dispatch("PLAYER_TARGET_CHANGED")
units.target = partyMember
dispatch("PLAYER_TARGET_CHANGED")
assert(targetReady:IsVisible() and targetReady.texture == "Interface\\RaidFrame\\ReadyCheck-Ready",
    "reselecting the same group member must restore their result during the hold")
units.target = nil
dispatch("PLAYER_TARGET_CHANGED")
advance_time(9)
checkReady(playerReady, "NotReady")
advance_time(2)
assert(not playerReady.shown and not targetReady.shown, "a result must expire with the target panel hidden")
group.readyUntil, units.player.readyStatus = GetTime() + 30, "waiting"
dispatch("READY_CHECK", "party1", 30)
checkReady(playerReady, "Waiting")
group.raid = 0
dispatch("RAID_ROSTER_UPDATE")
assert(not playerReady.shown and not targetReady.shown, "leaving the group must clear the check")
dispatch("READY_CHECK_FINISHED")
assert(not playerReady.shown, "a finish for the departed group cannot restore results")
group.party, group.readyUntil = 1, GetTime() + 30
dispatch("READY_CHECK", "party1", 30)
checkReady(playerReady, "Waiting")
dispatch("PLAYER_LEAVING_WORLD")
assert(not playerReady.shown, "the active check must clear during world transitions")
group.readyUntil, units.player.readyStatus = 0, "ready"
dispatch("PLAYER_ENTERING_WORLD")
assert(not playerReady.shown, "entering the world must ignore stale status from a finished check")
""")


def check_ready_check_deselected_before_finish():
    for token, away, initial, answer in (
        ("party1", "none", "ready", "ready"),
        ("raid2", "npc", "waiting", "ready"),
        ("party1", "self", "waiting", "notready"),
    ):
        lua = new_session()
        lua.globals().rosterToken = token
        lua.globals().awayTarget = away
        lua.globals().initialReady = initial
        lua.globals().finalReady = answer
        lua.execute(r"""
group.party, group.raid, group.readyUntil = 1, 0, 30
if rosterToken == "raid2" then group.party, group.raid = 0, 3 end
units.player.guid, units.player.readyStatus = "self", "ready"
member = {guid = "member", class = "MAGE", hp = 100, max = 100, reaction = 5,
    readyStatus = initialReady, inParty = group.party > 0, raidIndex = group.raid > 0 and 2 or nil}
units[rosterToken], units.target = member, member
""")
        finish_loading(lua)
        lua.execute(r"""
local icon = indicator("target", 68, 16)
assert(icon:IsVisible(), "the member's initial response must be observed")
if awayTarget == "self" then units.target = units.player
elseif awayTarget == "npc" then units.target = {hp = 100, max = 100, reaction = 2}
else units.target = nil end
dispatch("PLAYER_TARGET_CHANGED")
member.readyStatus = finalReady
dispatch("READY_CHECK_CONFIRM", rosterToken, finalReady == "ready" and 1 or 0)
group.readyUntil, units.player.readyStatus, member.readyStatus = 0, nil, nil
dispatch("READY_CHECK_FINISHED")
units.target = member
dispatch("PLAYER_TARGET_CHANGED")
local suffix = finalReady == "ready" and "Ready" or "NotReady"
assert(icon:IsVisible() and icon.texture == "Interface\\RaidFrame\\ReadyCheck-" .. suffix,
    "a member deselected before finish must retain their response, including later roster confirmations")
units.target = nil
dispatch("PLAYER_TARGET_CHANGED")
group.readyUntil, units.player.readyStatus = GetTime() + 30, "waiting"
dispatch("READY_CHECK", "player", 30)
units.target = member
dispatch("PLAYER_TARGET_CHANGED")
assert(not icon.shown, "a new check must not reuse a deselected member's previous result")
""")


def check_tapped_health_colors():
    # Catches missing tap ownership, shared-credit exceptions and stale faction/flag colors.
    lua = new_session()
    lua.execute(r'''
units.target = {hp=75, max=100, reaction=2, level=1, tapped=true}
''')
    finish_loading(lua)
    lua.execute(r'''
local target = panel("target")
local function color(r, g, b)
    assert(target.health.color[1] == r/255 and target.health.color[2] == g/255
        and target.health.color[3] == b/255, "target HP must reflect native tap ownership")
    for _, patch in ipairs(target.health.artwork) do
        assert(patch.color[1] == r/255 and patch.color[2] == g/255 and patch.color[3] == b/255)
    end
    assert(target.health.value == .75 and target.amount.text == "75" and target.percent.text == "75%")
end
color(143, 150, 153)
units.target.tappedByPlayer = true
dispatch("UNIT_FACTION", "target")
color(199, 64, 64)
units.target.tappedByPlayer, units.target.tappedByAllThreatList = false, true
dispatch("UNIT_FACTION", "target")
color(199, 64, 64)
units.target.tappedByAllThreatList = false
units.focus = units.target
dispatch("UNIT_FLAGS", "focus")
color(143, 150, 153)
units.target.tapped = false
dispatch("UNIT_FLAGS", "target")
color(199, 64, 64) -- A trivial-level NPC with available credit keeps its reaction color.
units.target.tapped, units.target.controlled = true, true
dispatch("UNIT_FACTION", "target")
color(199, 64, 64) -- Player-controlled pets do not use NPC tap colors.
units.target.class = "MAGE"
dispatch("PLAYER_TARGET_CHANGED")
color(112, 181, 196)
units.target = {hp=75, max=100, reaction=4}
dispatch("PLAYER_TARGET_CHANGED")
color(217, 196, 92)
units.target.target = {hp=50, max=100, reaction=2, tapped=true}
dispatch("UNIT_TARGET", "target")
local compact = panel("targettarget").health
assert(compact.color[1] == 143/255 and compact.color[2] == 150/255 and compact.color[3] == 153/255,
    "compact HP must use the same ownership rule")
units.target.target.tappedByPlayer = true
advance_time(.3)
assert(compact.color[1] == 199/255 and compact.color[2] == 64/255 and compact.color[3] == 64/255)
''')


def check_target_combat_feedback():
    # Catches missing target feedback and accidental dependence on the player's combat/threat.
    lua = new_session()
    lua.execute(r'''
units.target = {hp=75, max=100, reaction=2, combat=true, tapped=true, threatStatus=3}
''')
    finish_loading(lua)
    lua.execute(r'''
local target = panel("target")
local glow = assert(target.combatFeedback, "the selected target needs combat feedback")
local count = created_frame_count()
local function check()
    assert(glow:IsVisible(), "the target's own combat flag must show its halo")
    assert(not panel("player").combatFeedback:IsVisible(), "target combat must not imply player combat")
    for _, patch in ipairs(glow.glow) do
        assert(patch.color[1] == 217/255 and patch.color[2] == 196/255 and patch.color[3] == 92/255,
            "NPC threat must not be interpreted as incoming aggro")
    end
    assert(glow:GetFrameLevel() < target.health:GetFrameLevel() and not glow.mouse)
end
check() -- Selecting a mob already fighting somebody else works while the player is out of combat.
units.target.combat = false
dispatch("UNIT_FLAGS", "target")
assert(not glow:IsShown())
units.target.combat = true
units.focus = units.target
dispatch("UNIT_COMBAT", "focus", "WOUND")
check()
units.target.combat = false
advance_time(.3)
assert(not glow:IsShown(), "polling must catch combat ending without a unit event")
units.target.combat = true
advance_time(.3)
check()
for _, status in ipairs({"dead", "ghost", "offline"}) do
    units.target[status] = true
    dispatch("UNIT_HEALTH", "target")
    assert(not glow:IsShown(), "unavailable targets cannot retain the combat halo")
    units.target[status] = nil
    dispatch("UNIT_HEALTH", "target")
    check()
end
units.target = {hp=100, max=100, reaction=4}
dispatch("PLAYER_TARGET_CHANGED")
assert(not glow:IsShown(), "a new idle target must not inherit combat")
units.target = nil
dispatch("PLAYER_TARGET_CHANGED")
assert(not glow:IsShown())
run_slash("config on")
assert(glow:IsVisible(), "preview demonstrates target combat")
advance_time(.6)
assert(glow:IsVisible())
run_slash("config off")
assert(not glow:IsShown(), "leaving preview restores the absent target")
units.target = {hp=100, max=100, reaction=2, combat=true}
dispatch("PLAYER_TARGET_CHANGED")
check()
combat = true
dispatch("PLAYER_REGEN_DISABLED")
units.target.combat = false
dispatch("UNIT_FLAGS", "target")
assert(not glow:IsShown(), "an idle target stays dark even while the player is fighting")
units.target.combat = true
dispatch("UNIT_FLAGS", "target")
assert(glow:IsVisible())
dispatch("PLAYER_LEAVING_WORLD")
assert(not glow:IsShown(), "world transitions clear the target halo")
assert(created_frame_count() == count, "state changes must reuse target feedback artwork")
''')


def check_combat_frame_feedback():
    lua = new_session()
    lua.execute(r"""
units.pet = {guid = "pet", hp = 750, max = 1000, reaction = 5, combat = false, attacking = true}
""")
    finish_loading(lua)
    lua.execute(r"""
local player, pet = panel("player"), panel("pet")
assert(player.combatFeedback and pet.combatFeedback, "player and pet need independent HP combat feedback")
assert(not panel("targettarget").combatFeedback)
local playerGlow, petGlow = player.combatFeedback, pet.combatFeedback
assert(not playerGlow:IsVisible() and not petGlow:IsVisible())
assert(pet.attackIcon:IsVisible(), "the attack-mode icon stays independent of combat and aggro")
local count = created_frame_count()
local playerRegions, petRegions = #playerGlow.regions, #petGlow.regions
local function check(button, r, g, b, intensity)
    local feedback = button.combatFeedback
    assert(feedback:IsVisible() and not feedback.mouse and feedback:GetParent() == button)
    assert(feedback:GetFrameLevel() < button.health:GetFrameLevel(), "feedback cannot cover the HP fill or labels")
    for _, edge in ipairs(feedback.edges) do
        assert(edge.color[1] == r/255 and edge.color[2] == g/255 and edge.color[3] == b/255)
    end
    for _, patch in ipairs(feedback.glow) do
        assert(patch.texture == OwlStyle.media.unitFrameBar and patch.blend == "ADD"
            and patch.color[1] == r/255 and patch.color[2] == g/255 and patch.color[3] == b/255)
        assert(patch.color[4] > 0 and patch.color[4] <= 1)
        if intensity then assert(patch.color[4] > intensity, "aggro feedback must be stronger than ordinary combat") end
    end
    return feedback.glow[1].color[4]
end
combat = true
dispatch("PLAYER_REGEN_DISABLED")
local combatIntensity = check(player, 217, 196, 92)
assert(not petGlow:IsVisible(), "pet attack mode alone must not trigger the combat halo")
units.player.threatStatus = 1
dispatch("UNIT_THREAT_SITUATION_UPDATE", "player")
check(player, 181, 110, 69, combatIntensity)
for _, status in ipairs({2, 3}) do
    units.player.threatStatus = status
    dispatch("UNIT_THREAT_SITUATION_UPDATE", "player")
    check(player, 199, 64, 64, combatIntensity)
end
assert(not units.target, "the combat/aggro signal must work without any target")
units.pet.combat, units.pet.threatStatus = true, 0
dispatch("UNIT_FLAGS", "pet")
check(pet, 217, 196, 92)
units.pet.threatStatus = 1
dispatch("UNIT_THREAT_SITUATION_UPDATE", "pet")
check(pet, 181, 110, 69)
units.pet.threatStatus = 2
dispatch("UNIT_THREAT_LIST_UPDATE", "pet")
check(pet, 199, 64, 64, combatIntensity)
units.player.threatStatus, units.pet.threatStatus = nil, nil
advance_time(.3)
check(player, 217, 196, 92)
check(pet, 217, 196, 92)
units.pet.combat = false
advance_time(.3)
assert(not petGlow:IsVisible() and pet.attackIcon:IsVisible(), "stopping pet combat must clear only its halo")
units.player.dead = true
dispatch("UNIT_HEALTH", "player")
assert(not playerGlow:IsVisible(), "death must clear the halo even while the combat flag lingers")
units.player.dead = false
dispatch("UNIT_HEALTH", "player")
check(player, 217, 196, 92)
units.player.offline, units.pet.offline = true, true
advance_time(.3)
assert(not playerGlow:IsVisible() and not petGlow:IsVisible(), "offline units cannot retain combat feedback")
units.player.offline, units.pet.offline = false, false
units.pet.combat, units.pet.threatStatus = true, 3
advance_time(.3)
check(pet, 199, 64, 64)
units.pet = nil
advance_time(.3)
assert(not petGlow.shown, "a dismissed pet must clear its stored feedback")
units.pet = {guid = "replacement", hp = 750, max = 1000, reaction = 5, attacking = true}
advance_time(.3)
assert(not petGlow:IsVisible(), "a new pet cannot inherit the previous pet's aggro")
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(not playerGlow:IsVisible() and not petGlow:IsVisible())
run_slash("config on")
check(player, 217, 196, 92)
check(pet, 199, 64, 64)
dispatch("UNIT_THREAT_SITUATION_UPDATE", "player")
advance_time(.6)
check(player, 217, 196, 92)
run_slash("config off")
assert(not playerGlow:IsVisible() and not petGlow:IsVisible(), "leaving preview must restore real feedback")
combat, units.pet.combat, units.pet.threatStatus = true, true, 3
dispatch("UNIT_COMBAT", "pet")
check(pet, 199, 64, 64)
dispatch("PLAYER_LEAVING_WORLD")
assert(not playerGlow:IsVisible() and not petGlow:IsVisible(), "world transitions clear both halos")
assert(created_frame_count() == count and #playerGlow.regions == playerRegions and #petGlow.regions == petRegions,
    "all state changes must reuse the initial feedback artwork")
""")


def check_cursor_unit_menus():
    lua = new_session()
    lua.execute(r"""
units.target = {hp=100, max=100, reaction=5, class="MAGE", level=80, range={[1]=true,[2]=true}}
units.pet = {hp=100, max=100, reaction=5, level=80}
""")
    finish_loading(lua)
    lua.execute(r"""
local nativeCallbacks = {PlayerFrame.menu, TargetFrame.menu, PetFrame.menu}
local function checkAt(unit, x, y)
    DropDownList1:Hide()
    cursorX, cursorY = x, y
    rightClick(panel(unit))
    assert(openMenuUnit == unit and DropDownList1:IsVisible())
    local point, parent, relative, left, top = DropDownList1:GetPoint()
    assert(point == "TOPLEFT" and parent == nil and relative == "BOTTOMLEFT"
        and left == x + 8 and top == y - 8,
        unit .. " menu must open at the hardware click rather than the old Blizzard frame")
end
for _, unit in ipairs({"player", "target", "pet"}) do checkAt(unit, 300, 500) end
assert(PlayerFrame.menu == nativeCallbacks[1] and TargetFrame.menu == nativeCallbacks[2] and PetFrame.menu == nativeCallbacks[3],
    "cursor placement must not replace the native menu callbacks")
rightClick(panel("pet"))
assert(not DropDownList1:IsVisible(), "the next right click must keep the stock toggle-to-close behavior")
combat = true
for _, unit in ipairs({"player", "target", "pet"}) do checkAt(unit, 400, 600) end
checkAt("target", 400, 600)
cursorX, cursorY = 100, 100
advance_time(.2)
assert(select(4, DropDownList1:GetPoint()) == 408, "an open menu must not follow the cursor")
DropDownList1:Hide()
cursorX, cursorY = 1190, 10
rightClick(panel("target"))
local _, _, _, x, y = DropDownList1:GetPoint()
assert(x == 1002 and y == 258, "near screen edges the popup must open to the left and above")
assert(x >= 4 and x + DropDownList1:GetWidth() <= UIParent:GetWidth() - 4
    and y <= UIParent:GetHeight() - 4 and y - DropDownList1:GetHeight() >= 4)
DropDownList1:Hide()
UIParent:SetScale(.8)
menuScale = .5
cursorX, cursorY = 300, 300
rightClick(panel("target"))
assert(select(4, DropDownList1:GetPoint()) == 608 and select(5, DropDownList1:GetPoint()) == 592,
    "cursor coordinates must use the popup's effective scale")
DropDownList1:Hide()
spellTargeting = true
rightClick(panel("target"))
assert(not spellTargeting and not DropDownList1:IsVisible())
TargetFrame:Click("RightButton")
assert(select(2, DropDownList1:GetPoint()) == "TargetFrame",
    "spell cancellation must not leave a cursor context on a later stock-frame click")
DropDownList1:Hide()
ToggleDropDownMenu(1, nil, PlayerFrameDropDown, "OtherAnchor", 12, 34)
assert(select(2, DropDownList1:GetPoint()) == "OtherAnchor", "unrelated dropdown calls must keep their anchor")
ToggleDropDownMenu(2, nil, PlayerFrameDropDown, "SubmenuAnchor", 1, 2)
assert(submenuAnchor == "SubmenuAnchor" and select(2, DropDownList1:GetPoint()) == "OtherAnchor")
panel("player"):PreClick("RightButton")
ToggleDropDownMenu(2, nil, PlayerFrameDropDown, "NestedAnchor", 1, 2)
assert(select(2, DropDownList1:GetPoint()) == "OtherAnchor", "even an active click context must not move a submenu")
panel("player"):PostClick("RightButton")
DropDownList1:Hide()
local priorTarget = units.target
units.target = nil
panel("target"):Click("RightButton")
units.target = priorTarget
TargetFrame:Click("RightButton")
assert(select(2, DropDownList1:GetPoint()) == "TargetFrame",
    "a disappearing unit must not leave a cursor context on a later native menu")
""")


def check_pet_level():
    lua = new_session()
    lua.execute('units.pet = {guid="pet", name="Рысь", hp=100, max=100, reaction=5, level=80}')
    finish_loading(lua)
    lua.execute(r"""
local pet = panel("pet")
assert(pet.level and pet.level.text == "lv 80", "a readable pet level must appear at first show")
local point, parent, relative, x, y = pet.level:GetPoint()
assert(point == "RIGHT" and parent == pet and relative == "BOTTOMRIGHT" and x == -4 and y == 0,
    "pet level belongs on the lower HP edge with a right inset")
assert(pet.level.font[2] == 12 and pet.level.font[3] == "OUTLINE")
assert(pet:GetWidth() - 4 - pet.level:GetStringWidth() > pet.resource:GetWidth(),
    "pet level must fit in the free space right of its resource bar")
local frameCount = created_frame_count()
combat = true
units.pet.level = 79
dispatch("UNIT_LEVEL", "pet")
assert(pet.level.text == "lv 79", "pet level events must update safely in combat")
units.target = units.pet
dispatch("PLAYER_TARGET_CHANGED")
units.pet.level = 80
dispatch("UNIT_LEVEL", "pet")
assert(pet.level.text == "lv 80" and panel("target").level.text:match("80|r$"),
    "a selected pet must update both pet and target level labels")
units.pet.level = 79
dispatch("UNIT_LEVEL", "target")
assert(pet.level.text == "lv 79" and panel("target").level.text:match("79|r$"),
    "a target-alias level event must update both views of the same pet")
units.target = nil
dispatch("PLAYER_TARGET_CHANGED")
for _, level in ipairs({-1, 0, math.huge, 0/0}) do
    units.pet.level = level
    dispatch("UNIT_LEVEL", "pet")
    assert(pet.level.text == "", "unreadable pet levels must remain hidden")
end
units.pet.level = 78
dispatch("UNIT_LEVEL", "pet")
assert(pet.level.text == "lv 78")
combat = false
run_slash("config on")
assert(pet.level.text == "lv 80", "preview needs the same pet level renderer")
run_slash("config off")
assert(pet.level.text == "lv 78")
units.pet = nil
advance_time(.3)
assert(pet.level.text == "", "dismissal cannot leave the old pet level")
assert(created_frame_count() == frameCount)
""")


def check_ready_check_after_roster_load():
    for event in ("PARTY_MEMBERS_CHANGED", "RAID_ROSTER_UPDATE", "READY_CHECK_CONFIRM"):
        lua = new_session()
        lua.execute('units.player.readyStatus = "waiting"')
        finish_loading(lua)
        lua.globals().rosterEvent = event
        lua.execute(r"""
local ready = indicator("player", 124, 21)
assert(not ready.shown, "the group roster is unavailable at world entry")
group.party, group.readyUntil = 1, GetTime() + 30
dispatch(rosterEvent, "party1", 1)
assert(ready:IsVisible() and ready.texture == "Interface\\RaidFrame\\ReadyCheck-Waiting",
    "a late roster or confirmation must restore an active native check")
dispatch("READY_CHECK_FINISHED")
assert(ready:IsVisible() and ready.texture == "Interface\\RaidFrame\\ReadyCheck-NotReady")
advance_time(11)
dispatch("PARTY_MEMBERS_CHANGED")
dispatch("READY_CHECK_CONFIRM", "party1", 1)
assert(not ready.shown, "a stale native time-left value must not reopen an expired result")
group.readyUntil = GetTime() + 30
dispatch("READY_CHECK", "party1", 30)
assert(ready:IsVisible() and ready.texture == "Interface\\RaidFrame\\ReadyCheck-Waiting")
group.party = 0
dispatch("PARTY_MEMBERS_CHANGED")
group.party = 1
dispatch("PARTY_MEMBERS_CHANGED")
dispatch("READY_CHECK_CONFIRM", "party1", 1)
assert(not ready.shown, "rejoining a group must not recover a check cleared on departure")
""")


def check_pet_status_and_indicator_preview():
    lua = new_session()
    lua.execute(r"""
units.pet = {guid = "cat", name = "Рысь", hp = 750, max = 1000, reaction = 5,
    hunter = true, happiness = 3, attacking = true, raidMark = 6}
""")
    finish_loading(lua)
    lua.execute(r"""
local pet = panel("pet")
local happiness, combatIcon, attack = indicator("pet", 5, -34), indicator("pet", 35, -34), indicator("pet", 65, -34)
assert(happiness and combatIcon and attack, "pet state artwork must sit evenly in the selected row")
for _, icon in ipairs({happiness, combatIcon, attack}) do assert(icon.width == 18 and icon.height == 18) end
local function checkAtlasIcon(icon, u, v)
    local glyph = icon.regions[2]
    assert(glyph.texture == "Interface\\AddOns\\OwlStyle\\Media\\Icons\\UnitFrames.tga"
        and glyph.texCoord[1] == u and glyph.texCoord[3] == v)
end
checkAtlasIcon(combatIcon, 0, .5)
checkAtlasIcon(attack, .75, .25)
assert(happiness:IsVisible() and happiness.texture == "Interface\\PetPaperDollFrame\\UI-PetHappiness"
    and happiness.texCoord[1] == 0 and happiness.texCoord[2] == .1875)
assert(attack:IsVisible() and not combatIcon.shown, "reload must show attacking without assuming pet combat")
combat = true
units.pet.happiness, units.pet.attacking, units.pet.combat = 1, false, true
dispatch("PET_ATTACK_STOP")
dispatch("UNIT_HAPPINESS", "pet")
assert(not attack.shown and combatIcon:IsVisible(), "stop attacking must keep the independent combat icon")
assert(happiness.texCoord[1] == .375 and happiness.texCoord[2] == .5625 and happiness.texCoord[4] == .359375)
units.pet.happiness, units.pet.attacking = 2, true
dispatch("UNIT_HAPPINESS", "pet")
dispatch("PET_ATTACK_START")
assert(attack:IsVisible() and combatIcon:IsVisible() and happiness.texCoord[1] == .1875)
units.pet.combat = false
dispatch("UNIT_FLAGS", "pet")
assert(not combatIcon.shown and attack:IsVisible(), "the pet's unit flags must refresh its independent combat state")
units.pet.combat = true
dispatch("UNIT_FLAGS", "pet")
assert(combatIcon:IsVisible() and attack:IsVisible())
units.pet.combat = false
advance_time(.3)
assert(not combatIcon.shown and attack:IsVisible(), "a pet may leave combat while the player remains in combat")
units.pet.dead = true
dispatch("UNIT_HEALTH", "pet")
assert(not happiness.shown and not combatIcon.shown and not attack.shown)
units.pet = {guid = "elemental", hp = 500, max = 500, reaction = 5, happiness = 3}
dispatch("UNIT_PET", "player")
assert(not happiness.shown and not combatIcon.shown and not attack.shown, "a replacement pet cannot inherit the old state")
units.pet = nil
advance_time(.3)
assert(not pet:IsVisible() and not happiness.shown and not attack.shown)
units.pet = {guid = "owl", hunter = true, hp = 250, max = 500, reaction = 5, happiness = 3, combat = true}
advance_time(.3)
assert(happiness:IsVisible() and combatIcon:IsVisible() and not attack.shown,
    "first secure show must initialize pet statuses before pet events")
local frames = created_frame_count()
local playerReady, targetReady = indicator("player", 124, 21), indicator("target", 68, 16)
local pvp = indicator("player", -10, 5).regions[1]
local playerMark, targetMark = panel("player").raidMark, panel("target").raidMark
local compactMark = panel("targettarget").raidMark
run_slash("config on")
assert(not targetReady:IsVisible() and pet.mouse, "preview must be deferred during combat")
combat = false
dispatch("PLAYER_REGEN_ENABLED")
for _, icon in ipairs({happiness, combatIcon, attack, playerReady, pvp,
    playerMark, targetMark, compactMark, pet.raidMark}) do
    assert(icon:IsVisible(), "preview must show every selected indicator")
end
assert(not targetReady.shown, "the NPC sample target has no ready status")
group.party, group.readyUntil, units.player.readyStatus = 1, GetTime() + 15, "notready"
dispatch("READY_CHECK", "party1", 15)
assert(playerReady.texture == "Interface\\RaidFrame\\ReadyCheck-Ready", "live events must not redraw demo values")
group.readyUntil, units.player.readyStatus = 0, nil
dispatch("READY_CHECK_FINISHED")
units.player.ffa = true
dispatch("UNIT_FACTION", "player")
units.pet.hunter, units.pet.combat = false, false
dispatch("PET_UI_UPDATE")
run_slash("config off")
assert(pet.mouse and not happiness.shown and not combatIcon.shown and not attack.shown)
assert(pvp.texture == "Interface\\TargetingFrame\\UI-PVP-FFA" and pvp:IsVisible())
assert(playerReady.texture == "Interface\\RaidFrame\\ReadyCheck-NotReady" and playerReady:IsVisible())
assert(not targetReady.shown and not playerMark.shown and not targetMark.shown and not compactMark.shown and not pet.raidMark.shown)
assert(created_frame_count() == frames, "states and preview must reuse initialized frame artwork")
""")


def check_fixed_small_icon_textures():
    for legacy_choice in (None, "a", "b", "c", "unknown"):
        lua = new_session()
        lua.globals().OwlUnitFramesDB = lua.table_from({"iconTextureSample": legacy_choice})
        finish_loading(lua)
        lua.execute(r"""
local player = panel("player")
local frameCount = created_frame_count()
local icons = {player.icons.leader, player.icons.loot}
local anchors = {{icons[1]:GetPoint()}, {icons[2]:GetPoint()}}
local coordinates = {{.75, 1, 0, .25}, {.25, .5, .25, .5}}
local function check()
    assert(OwlUnitFramesDB.iconTextureSample == nil, "retired texture preferences must be discarded")
    for index, icon in ipairs(icons) do
        assert(icon == player.icons[index == 1 and "leader" or "loot"] and #icon.regions == 2)
        assert(icon.width == 18 and icon.height == 18, "32px source artwork must retain the 18 UI display size")
        local anchor = {icon:GetPoint()}
        for field = 1, 5 do assert(anchor[field] == anchors[index][field], "fixed textures must retain icon placement") end
        for _, layer in ipairs(icon.regions) do
            assert(layer.texture == "Interface\\AddOns\\OwlStyle\\Media\\Icons\\UnitFrames32.tga",
                "both layers must always use the approved 32px artwork")
            for field = 1, 4 do assert(layer.texCoord[field] == coordinates[index][field]) end
        end
    end
    for key, icon in pairs(player.icons) do
        if key ~= "leader" and key ~= "loot" then
            for _, layer in ipairs(icon.regions) do
                assert(layer.texture == "Interface\\AddOns\\OwlStyle\\Media\\Icons\\UnitFrames.tga",
                    "unrelated icons must retain the original atlas")
            end
        end
    end
    assert(created_frame_count() == frameCount, "preview and obsolete commands must reuse the existing artwork")
end
check()
for _, command in ipairs({"icons", "icons a", "icons b", "icons c"}) do
    local message = run_slash(command)
    assert(message:find("/owlframes config", 1, true) and not message:find("/owlframes icons", 1, true),
        "retired commands must fall back to the remaining command help")
    assert(not OwlUnitFramesDB.configMode, "retired commands must not change preview mode")
    check()
end
run_slash("config on")
assert(icons[1]:IsVisible() and icons[2]:IsVisible())
check()
combat = true
run_slash("icons a")
check()
combat = false
dispatch("PLAYER_REGEN_ENABLED")
run_slash("config off")
check()
""")


def check_swing_preview():
    # Catches stale preview progress in live play and accidental coupling to mana visibility.
    lua = new_session()
    finish_loading(lua)
    lua.execute(r"""
local player = panel("player")
local bar = assert(player.swing, "the selected autoattack bar must exist")
assert(not bar:IsShown(), "live play must not invent a swing before an observed attack")
local resource = player.resource
local resourcePoint = {resource:GetPoint()}
run_slash("config on")
assert(bar:IsVisible() and bar.fill.value == .5, "config must show the autoattack bar")
assert(bar:GetWidth() == resource:GetWidth() and bar:GetHeight() == 6 and not bar.mouse and not bar.fill.mouse)
local point, relative, anchor, x, y = bar:GetPoint()
assert(point == "BOTTOM" and relative == resource and anchor == "TOP" and x == 0 and y == 16,
    "autoattack must sit above the unchanged resource and its raised text")
assert(bar:GetParent() == player, "vehicle visibility must not depend on resource availability")
assert(bar.fill.color[1] == 143/255 and bar.fill.color[2] == 150/255 and bar.fill.color[3] == 153/255)
assert(bar.fill:GetStatusBarTexture().alpha == 0, "native fill must not cover the rounded artwork")
assert(#bar.regions == 9, "autoattack must reuse its shared track artwork")
local frames = created_frame_count()
setVehicleUI(true)
assert(not bar:IsVisible(), "the preview bar must hide behind the native vehicle UI")
setVehicleUI(false)
assert(bar:IsVisible())
combat = true
run_slash("config off")
assert(bar:IsVisible(), "preview changes during combat must wait for safe application")
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(not bar:IsShown() and bar.fill.value == 0, "leaving config must clear preview progress")
for _ = 1, 3 do run_slash("config on"); run_slash("config off") end
assert(created_frame_count() == frames, "autoattack must reuse its frames and artwork")
local after = {resource:GetPoint()}
for i = 1, 5 do assert(after[i] == resourcePoint[i], "resource placement must stay unchanged") end
""")



def swing_session():
    lua = new_session()
    finish_loading(lua)
    lua.execute(r"""
units.player.guid = "PLAYER"
bar = panel("player").swing
function swing_log(event, source, dest, ...)
    dispatch("COMBAT_LOG_EVENT_UNFILTERED", GetTime(), event, source or "PLAYER", "Игрок", 0,
        dest or "TARGET", "Цель", 0, ...)
end
function hit() swing_log("SWING_DAMAGE", "PLAYER", "TARGET", 100) end
function melee()
    dispatch("PLAYER_ENTER_COMBAT")
    hit()
end
function swing_check(total, remaining, fraction)
    assert(bar:IsVisible() and bar.durationText.text == total and bar.remainingText.text == remaining,
        "wrong visible swing times: " .. bar.durationText.text .. "/" .. bar.remainingText.text)
    if fraction then assert(math.abs(bar.fill.value - fraction) < .000001, "wrong swing fraction") end
end
function swing_hidden()
    assert(not bar:IsShown() and bar.fill.value == 0 and bar.durationText.text == "" and bar.remainingText.text == "")
end
""")
    return lua


def check_quartz_swing_events():
    # Expectations transcribed from the installed Quartz Swing event handlers, not Owl helpers.
    lua = swing_session()
    lua.execute(r"""
local frameCount = created_frame_count()
hit(); swing_hidden() -- Quartz accepts white swings only while its melee mode is armed.
dispatch("PLAYER_ENTER_COMBAT")
swing_log("SWING_DAMAGE", "OTHER"); swing_hidden()
swing_log("SWING_DAMAGE", "PET"); swing_hidden()
swing_log("SPELL_DAMAGE", "PLAYER", "TARGET", 133, "Огненный шар", 4); swing_hidden()
hit(); advance_time(.5); swing_check("2.0", "1.5", .25)
local started = bar.started
for _, event in ipairs({"UPDATE_SHAPESHIFT_FORM", "PLAYER_EQUIPMENT_CHANGED", "PLAYER_TARGET_CHANGED"}) do
    dispatch(event, event == "PLAYER_EQUIPMENT_CHANGED" and 16 or nil)
    assert(bar.started == started, "Quartz does not cancel a running timer on " .. event)
end
dispatch("UNIT_SPELLCAST_SUCCEEDED", "player", "Лунный огонь", "", 1)
swing_check("2.0", "1.5", .25)
mainSpeed = 4
dispatch("UNIT_ATTACK_SPEED", "player"); swing_check("2.0", "1.5", .25)
dispatch("UNIT_ATTACK", "player"); swing_check("4.0", "3.5", .125)
assert(bar.started == started, "Quartz changes duration, never rescales starttime on UNIT_ATTACK")
dispatch("PLAYER_LEAVE_COMBAT")
mainSpeed = 1
dispatch("UNIT_ATTACK", "player"); swing_check("4.0", "3.5", .125)
hit(); assert(bar.started == started, "stopped mode must ignore newly arriving white swings")
advance_time(.5); swing_check("4.0", "3.0", .25)
melee(); swing_check("1.0", "1.0", 0)
-- Mode eligibility follows Quartz UnitDamage with its explicit druid exception.
dispatch("PLAYER_LEAVING_WORLD"); dispatch("PLAYER_ENTERING_WORLD"); swing_hidden()
units.player.class, offSpeed = "WARRIOR", 1.5
melee(); swing_hidden()
units.player.class = "DRUID"
melee(); swing_check("1.0", "1.0", 0)
-- Five on-next-swing replacements start the melee clock even outside armed white-swing mode.
for _, id in ipairs({78, 845, 6807, 2973, 56815}) do
    dispatch("PLAYER_LEAVE_COMBAT")
    advance_time(.2)
    local oldStart = bar.started
    dispatch("UNIT_SPELLCAST_SUCCEEDED", "player", GetSpellInfo(id), "Высший ранг", id)
    swing_check("1.0", "1.0", 0)
    assert(bar.started > oldStart, "each next-swing replacement must independently restart its clock")
end
offSpeed, mainSpeed = nil, 2
melee(); advance_time(.4)
-- Quartz multiplies the period by .6; it does not apply an independently invented parry formula.
swing_log("SWING_MISSED", "ENEMY", "PLAYER", "PARRY")
swing_check("1.2", "0.8", 1/3)
dispatch("PLAYER_LEAVE_COMBAT")
swing_log("SWING_MISSED", "ENEMY", "PLAYER", "PARRY")
swing_check("1.2", "0.8", 1/3)
-- A stopped/paused mode still finishes its existing clock, as does a dead player in Quartz.
units.player.dead = true; dispatch("PLAYER_DEAD"); swing_check("1.2", "0.8", 1/3)
advance_time(.81); swing_check("1.2", "0", 1)
advance_time(.01); swing_hidden()
units.player.dead = nil
melee(); setVehicleUI(true); assert(not bar:IsVisible())
setVehicleUI(false); swing_hidden()
melee(); dispatch("PLAYER_LEAVING_WORLD"); swing_hidden()
dispatch("PLAYER_ENTERING_WORLD"); hit(); swing_hidden()
-- Invalid speeds are ignored, never used to erase an already valid countdown.
melee(); advance_time(.2)
local validStart = bar.started
for _, speed in ipairs({0, -1, math.huge, 0/0}) do
    mainSpeed = speed; dispatch("UNIT_ATTACK", "player"); hit()
    assert(bar.started == validStart and bar:IsVisible())
end
assert(created_frame_count() == frameCount, "event handling must reuse all frames")
""")


def check_quartz_proc_and_slam():
    lua = swing_session()
    lua.execute(r"""
units.player.class = "WARRIOR"
melee(); advance_time(.7)
local started = bar.started
-- Quartz only recognizes its named Sword Specialization proc; no general .1s burst guess.
swing_log("SPELL_EXTRA_ATTACKS", "PLAYER", "PLAYER", 999, "Другой прок", 1, 2)
hit(); assert(bar.started > started)
advance_time(.7); started = bar.started
swing_log("SPELL_EXTRA_ATTACKS", "PLAYER", "PLAYER", 12281, GetSpellInfo(12281), 1, 2)
advance_time(.2); hit()
assert(bar.started == started, "sword proc consumes one own hit even outside the former .1s heuristic")
hit(); assert(bar.started > started, "Quartz suppresses one hit, not the extra-attack amount")
advance_time(.5); swing_check("2.0", "1.5", .25)
dispatch("UNIT_SPELLCAST_SUCCEEDED", "player", GetSpellInfo(1464), "", 1)
swing_check("2.0", "1.5", .25) -- instant Slam has no start event.
dispatch("UNIT_SPELLCAST_START", "player", GetSpellInfo(1464), "", 2)
advance_time(1.3); swing_check("2.0", "1.5", .25)
dispatch("UNIT_SPELLCAST_STOP", "player", GetSpellInfo(1464), "", 2)
dispatch("UNIT_SPELLCAST_FAILED", "player", GetSpellInfo(1464), "", 2)
advance_time(.2); swing_check("2.0", "1.5", .25)
dispatch("UNIT_SPELLCAST_SUCCEEDED", "player", GetSpellInfo(1464), "", 99)
advance_time(.5); swing_check("2.0", "1.0", .5)
melee(); advance_time(.5)
dispatch("UNIT_SPELLCAST_START", "player", GetSpellInfo(1464), "", 3)
advance_time(.5); swing_check("2.0", "1.5", .25)
dispatch("UNIT_SPELLCAST_INTERRUPTED", "player", GetSpellInfo(1464), "", 3)
swing_check("2.0", "1.0", .5) -- interruption returns to the original deadline.
-- Quartz only registers Slam start/interruption for warriors.
units.player.class = "DRUID"
melee(); advance_time(.5)
dispatch("UNIT_SPELLCAST_START", "player", GetSpellInfo(1464), "", 4)
advance_time(.5); swing_check("2.0", "1.0", .5)
""")


def check_quartz_ranged_and_countdown():
    lua = swing_session()
    lua.execute(r"""
local total, remaining = bar.durationText, bar.remainingText
for _, label in ipairs({total, remaining}) do
    assert(label.font[1] == OwlStyle.media.healthFont and label.font[2] == 12 and label.font[3] == "OUTLINE")
end
dispatch("START_AUTOREPEAT_SPELL")
dispatch("UNIT_SPELLCAST_SUCCEEDED", "player", GetSpellInfo(5019), "", 1)
swing_hidden() -- The installed Quartz only starts this timer for spell 75, not a separate wand spell.
for _, id in ipairs({75}) do
    rangedSpeed = 2.3
    dispatch("START_AUTOREPEAT_SPELL")
    dispatch("UNIT_SPELLCAST_SUCCEEDED", "player", GetSpellInfo(id), "", id)
    swing_check("2.3", "2.3", 0)
    advance_time(.8); swing_check("2.3", "1.5")
    local started = bar.started
    dispatch("STOP_AUTOREPEAT_SPELL")
    dispatch("START_AUTOREPEAT_SPELL")
    assert(bar.started == started)
    swing_log("RANGE_DAMAGE", "PLAYER", "TARGET", id, GetSpellInfo(id), 1)
    rangedSpeed = 4; dispatch("UNIT_ATTACK", "player")
    swing_check("2.3", "1.5") -- Quartz's ranged period stays fixed until its next shot.
    advance_time(1.46); swing_check("2.3", "0.1")
    advance_time(.05); swing_check("2.3", "0", 1)
    advance_time(.01); swing_hidden()
end
mainSpeed = 2
melee(); advance_time(.5)
run_slash("config on"); swing_check("2.3", "1.2", .5)
advance_time(10); swing_check("2.3", "1.2", .5)
run_slash("config off"); swing_hidden()
hit(); swing_check("2.0", "2.0", 0)
run_slash("config on")
dispatch("PLAYER_LEAVE_COMBAT")
run_slash("config off")
hit(); swing_hidden()
""")
    previous_locale = lua.eval("os.setlocale(nil, 'numeric')")
    try:
        lua.eval("os.setlocale('Russian_Russia.1251', 'numeric') or os.setlocale('ru_RU.UTF-8', 'numeric') or os.setlocale('ru-RU', 'numeric')")
        lua.execute(r"""
mainSpeed = 2.3
melee()
assert(bar.durationText.text == "2.3" and bar.remainingText.text == "2.3")
""")
    finally:
        lua.globals().os.setlocale(previous_locale, "numeric")


def check_quartz_pending_slam_and_changed_deadline():
    # Review regressions against Quartz: a cast precedes the first hit; a period grows after zero.
    lua = swing_session()
    lua.execute(r"""
units.player.class = "WARRIOR"
dispatch("PLAYER_ENTER_COMBAT")
dispatch("UNIT_SPELLCAST_START", "player", GetSpellInfo(1464), "", 1)
advance_time(.2); hit()
advance_time(.5)
dispatch("UNIT_SPELLCAST_SUCCEEDED", "player", GetSpellInfo(1464), "", 1)
-- Quartz has 2.2s raw left here; the one-bar display clamps its fill to the valid range.
swing_check("2.0", "2.0", 0)
advance_time(.5); swing_check("2.0", "1.7", .15)
dispatch("PLAYER_LEAVING_WORLD"); dispatch("PLAYER_ENTERING_WORLD")
melee(); advance_time(2); swing_check("2.0", "0", 1)
mainSpeed = 4
dispatch("UNIT_ATTACK", "player"); swing_check("4.0", "2.0", .5)
advance_time(.01); swing_check("4.0", "2.0", .5025)
""")


check_quartz_pending_slam_and_changed_deadline()
check_quartz_swing_events()
check_quartz_proc_and_slam()
check_quartz_ranged_and_countdown()
check_swing_preview()

def check_native_action_bar_layout():
    # Catches swapped slot rows, lost secure parents, displaced side/vehicle bars,
    # and protected layout writes on combat reload or repeated configuration.
    lua = new_session()
    finish_loading(lua)
    lua.execute(r'''
local bars = assert(panel("player").actionBars, "central native action bars must be positioned")
local function anchor(frame, owner, point, relativePoint, x, y)
    local p, r, a, dx, dy = frame:GetPoint()
    assert(p==point and r==owner and a==relativePoint and dx==x and dy==y,
        "wrong action bar anchor")
    assert(frame:GetNumPoints()==1)
end
assert(bars.main.width==269 and bars.main.height==74)
assert(bars.bottomLeft.width==425 and bars.bottomLeft.height==35)
assert(bars.bottomRight.width==425 and bars.bottomRight.height==35)
anchor(bars.main, panel("player").resource, "TOP", "BOTTOM", 0, -16)
anchor(bars.bottomLeft, bars.main, "TOP", "BOTTOM", 0, -16)
anchor(bars.bottomRight, bars.bottomLeft, "TOP", "BOTTOM", 0, -4)
assert(bars.main:GetParent()==UIParent and bars.bottomLeft:GetParent()==UIParent,
    "action bars must not inherit hidden resource or dead unit visibility")
for _, prefix in ipairs({"Action", "BonusAction"}) do
    for i, position in ipairs({{0,0},{39,0},{78,0},{117,0},{156,0},{195,0},{234,0},
                              {0,-39},{39,-39},{78,-39},{117,-39},{156,-39}}) do
        local b = _G[prefix.."Button"..i]
        assert(b.width==35 and b.height==35 and b.id==i)
        anchor(b, bars.main, "TOPLEFT", "TOPLEFT", position[1], position[2])
    end
end
-- Native panel boundaries may split a visual row, never duplicate a slot.
local rows = {
    {bars.main, -39, {"MultiBarBottomLeftButton1","MultiBarBottomLeftButton2"}, 195},
    {bars.bottomLeft, 0, {"MultiBarBottomLeftButton3","MultiBarBottomLeftButton4",
        "MultiBarBottomLeftButton5","MultiBarBottomLeftButton6","MultiBarBottomLeftButton7",
        "MultiBarBottomLeftButton8","MultiBarBottomLeftButton9","MultiBarBottomLeftButton10",
        "MultiBarBottomLeftButton11","MultiBarBottomLeftButton12","MultiBarBottomRightButton1"}, 0},
    {bars.bottomRight, 0, {"MultiBarBottomRightButton2","MultiBarBottomRightButton3",
        "MultiBarBottomRightButton4","MultiBarBottomRightButton5","MultiBarBottomRightButton6",
        "MultiBarBottomRightButton7","MultiBarBottomRightButton8","MultiBarBottomRightButton9",
        "MultiBarBottomRightButton10","MultiBarBottomRightButton11","MultiBarBottomRightButton12"}, 0},
}
assert(MultiBarBottomLeft:GetAttribute("actionpage")==6)
assert(MultiBarBottomRight:GetAttribute("actionpage")==5)
for _, row in ipairs(rows) do
    for i, name in ipairs(row[3]) do
        local b = _G[name]
        assert(b.width==35 and b.height==35)
        anchor(b, row[1], "TOPLEFT", "TOPLEFT", row[4]+(i-1)*39, row[2])
    end
end
for _, original in ipairs(nativeActions) do
    local b = original.button
    local sameParent = b:GetParent()==original.parent
    if original.parent==MainMenuBarArtFrame then
        sameParent = sameParent or b:GetParent():GetParent()==original.parent
    end
    assert(sameParent and b.OnClick==original.onClick and b.attrs==original.attrs,
        "native action lifecycle must remain owned by Blizzard")
    assert(b:GetAttribute("useparent-actionpage")==true)
    if b.parent==MultiBarRight or b.parent==MultiBarLeft or b.parent==VehicleMenuBar then
        assert(b.points[1]==original.point and b.width==36 and b.height==36,
            "right and vehicle buttons must be untouched")
    end
end
local leftButton = MultiBarBottomLeftButton1
MultiBarBottomLeft:Hide()
assert(not leftButton:IsVisible(), "the WoW lower-left toggle must still control the bar")
MultiBarBottomLeft:Show()
assert(leftButton:IsVisible())
-- Empty form slots must not expose populated normal-page buttons underneath.
BonusActionButton8:Hide()
assert(ActionButton8:IsVisible())
combat = true
nativeBonusVisible(true)
assert(not ActionButton8:IsVisible() and not BonusActionButton8:IsVisible(),
    "an empty form slot must not display or receive clicks for a normal-page action")
assert(not ActionButton1:IsVisible() and BonusActionButton1:IsVisible())
nativeBonusVisible(false)
assert(ActionButton8:IsVisible() and not BonusActionButton1:IsVisible(),
    "leaving a form in combat must restore the normal page")
combat = false
local count = created_frame_count()
local originalPoint = ActionButton1.points[1]
combat = true
run_slash("config on")
dispatch("DISPLAY_SIZE_CHANGED")
dispatch("PLAYER_ENTERING_WORLD")
assert(ActionButton1.points[1]==originalPoint)
combat = false
dispatch("PLAYER_REGEN_ENABLED")
run_slash("config off")
dispatch("PLAYER_LEAVING_WORLD"); dispatch("PLAYER_ENTERING_WORLD")
assert(created_frame_count()==count and ActionButton1.points[1]==originalPoint,
    "native bar placement must not allocate or repeat on settings changes")
''')
    lua = new_session()
    lua.execute('combat = true')
    finish_loading(lua)
    lua.execute(r'''
assert(ActionButton1.width==36, "initial protected layout must wait for combat to end")
combat = false
dispatch("PLAYER_REGEN_ENABLED")
assert(ActionButton1.width==35 and BonusActionButton12.width==35)
''')
    lua = new_session()
    lua.execute('nativeBonusVisible(true)')
    finish_loading(lua)
    lua.execute(r'''
assert(not ActionButton1:IsVisible() and BonusActionButton1:IsVisible(),
    "reload while already in a form must hide the normal page immediately")
''')


check_native_action_bar_layout()
check_fixed_small_icon_textures()
check_main_raid_marks()
check_player_pvp()
check_ready_check()
check_ready_check_deselected_before_finish()
check_ready_check_after_roster_load()
check_tapped_health_colors()
check_target_combat_feedback()
check_combat_frame_feedback()
check_cursor_unit_menus()
check_pet_level()
check_pet_status_and_indicator_preview()
print("PASS: Lua 5.1; OwlUnitFrames HP, resources, autoattack, names, threat gauge, ready checks, PvP, raid marks, pet statuses, secure visibility and preview.")
