"""Exercise the native options entry and hover bindings without changing game buttons."""
from unit_frames_config_test import new_session, finish_loading


def session(profile=2):
    lua = new_session()
    lua.execute(r'''
bindingProfile = 2
bindings = { ["1"]="ACTIONBUTTON1", ["NUMPAD1"]="ACTIONBUTTON1", ["Q"]="STRAFELEFT",
    ["SHIFT-Q"]="MULTIACTIONBAR1BUTTON4", ["MOUSEWHEELDOWN"]="CAMERAZOOMOUT", ["Z"]="CLICK Other:LeftButton" }
bindingCommands = {"HEADER_ACTIONBAR","ACTIONBUTTON1","STRAFELEFT","MULTIACTIONBAR1BUTTON4",
    "CAMERAZOOMOUT"} -- Dynamic CLICK bindings need not be enumerated as commands.
bindingWrites, saves = {}, {}
function GetCurrentBindingSet() return bindingProfile end
function GetNumBindings() return #bindingCommands end
function GetBinding(i) return bindingCommands[i] end
function GetBindingKey(command)
    local keys={}
    for key,value in pairs(bindings) do if value==command then keys[#keys+1]=key end end
    table.sort(keys); return unpack(keys)
end
function GetBindingAction(key) return bindings[key] or "" end
function SetBinding(key,command)
    assert(not combat,"bindings cannot be written in combat")
    bindingWrites[#bindingWrites+1] = {key,command}
    if rejectKey==key and command==rejectCommand then return false end
    bindings[key]=command
    local found=false
    for _,value in ipairs(bindingCommands) do if value==command then found=true end end
    if command and not found and not command:match("^CLICK ") then bindingCommands[#bindingCommands+1]=command end
    dispatch("UPDATE_BINDINGS")
    return true
end
function SaveBindings(profile) assert(not combat); saves[#saves+1]=profile; dispatch("UPDATE_BINDINGS") end
function LoadBindings() error("cancel must preserve current unsaved bindings, not reload a profile") end
function IsShiftKeyDown() return shift end
function IsControlKeyDown() return ctrl end
function IsAltKeyDown() return alt end
function hover(name)
    for _,overlay in ipairs(OwlUIBindingMode.overlays) do
        if overlay.source==_G[name] then
            assert(overlay:IsVisible(),"binding overlay is not visible: "..name)
            if hovered and hovered.OnLeave then hovered:OnLeave() end
            hovered=overlay; overlay:OnEnter(); return overlay
        end
    end
    error("missing overlay: "..name)
end
function key(value) OwlUIBindingMode:OnKeyDown(value) end
function startBindings()
    OwlUIBindingOptionsPanel.bindButton:OnClick()
    assert(OwlUIBindingMode:IsShown() and OwlUIBindingMode.keyboard)
end
function stopBindings(save)
    if save then OwlUIBindingMode.saveButton:OnClick() else OwlUIBindingMode.cancelButton:OnClick() end
    assert(not OwlUIBindingMode:IsShown() and not OwlUIBindingMode.keyboard)
end
''')
    lua.globals().bindingProfile = profile
    finish_loading(lua)
    return lua


lua = session()
lua.execute(r'''
assert(#addonCategories==3 and addonCategories[1].name=="Owl UI","register native addon categories")
assert(addonCategories[1].title:GetText()=="Owl UI")
assert(OwlUIBindingOptionsPanel.name=="Настройка кнопок" and OwlUIBindingOptionsPanel.parent=="Owl UI")
assert(OwlUIBindingOptionsPanel.bindButton:GetText()=="Настроить клавиши")
assert(not OwlUIBindingMode:IsShown() and #bindingWrites==0)
assert(OwlUIBindingMode.instructions:GetText()=="Наведи курсор мыши на нужную ячейку панели:\n\nБинд - нажми нужную комбинацию или кнопку.\nОчистить - Esc.")
assert(OwlUIBindingMode.resetButton:GetText()=="Сбросить все")
local nativeClick,nativeParent,nativeAttributes=ActionButton1.OnClick,ActionButton1:GetParent(),ActionButton1.attrs
startBindings()
hover("ActionButton1")
key("LSHIFT"); key("UNKNOWN")
key("Q")
assert(bindings.Q=="STRAFELEFT" and #bindingWrites==0,"staged edits cannot change live bindings")
assert(OwlUIBindingMode.selectedText:GetText():find("Q",1,true))
assert(OwlUIBindingMode.status:GetText():find("STRAFELEFT",1,true),"show the displaced command")
stopBindings(false)
assert(bindings.Q=="STRAFELEFT" and bindings["1"]=="ACTIONBUTTON1" and #bindingWrites==0 and #saves==0)
assert(ActionButton1.OnClick==nativeClick and ActionButton1:GetParent()==nativeParent and ActionButton1.attrs==nativeAttributes)
startBindings(); hover("ActionButton1"); key("Q"); stopBindings(true)
assert(bindings.Q=="ACTIONBUTTON1" and bindings["1"]=="ACTIONBUTTON1" and bindings.NUMPAD1=="ACTIONBUTTON1")
assert(bindings.Z=="CLICK Other:LeftButton" and #saves==1 and saves[1]==2)
assert(OwlUIBindingMode.status:GetText():find("сохран",1,true))
startBindings(); hover("MultiBarBottomLeftButton4")
shift,ctrl,alt=true,true,true; key("E"); shift,ctrl,alt=false,false,false
hover("MultiBarBottomRightButton12"):OnMouseDown("Button4")
hover("MultiBarRightButton2"):OnMouseWheel(1)
hover("MultiBarLeftButton9"):OnMouseDown("MiddleButton")
hover("ShapeshiftButton3"); key("R")
stopBindings(true)
assert(bindings["ALT-CTRL-SHIFT-E"]=="MULTIACTIONBAR1BUTTON4")
assert(bindings.BUTTON4=="MULTIACTIONBAR2BUTTON12" and bindings.MOUSEWHEELUP=="MULTIACTIONBAR3BUTTON2")
assert(bindings.BUTTON3=="MULTIACTIONBAR4BUTTON9" and bindings.R=="SHAPESHIFTBUTTON3")
-- Empty buttons remain bindable through overlays; hidden panels do not appear.
ActionButton8:Hide()
startBindings(); hover("ActionButton8"); key("T")
hover("ActionButton1"); key("ESCAPE")
assert(bindings["1"]=="ACTIONBUTTON1","clearing remains staged until save")
stopBindings(true)
assert(bindings.T=="ACTIONBUTTON8" and not bindings["1"] and not bindings.NUMPAD1 and not bindings.Q)
startBindings(); hover("ActionButton2")
local writes=#bindingWrites
hovered:OnMouseDown("LeftButton"); hovered:OnMouseDown("RightButton")
hovered:OnLeave(); key("G"); key("ESCAPE")
assert(not OwlUIBindingMode:IsShown() and #bindingWrites==writes)
local frames=created_frame_count()
startBindings(); stopBindings(false)
assert(created_frame_count()==frames,"reopening the mode must reuse overlays")
MultiBarRight:Hide()
startBindings()
for _,overlay in ipairs(OwlUIBindingMode.overlays) do
    if overlay.source==MultiBarRightButton1 then assert(not overlay:IsVisible()) end
end
assert(not MultiBarRight:IsShown(),"binding mode cannot enable hidden native panels")
stopBindings(false)
''')

lua = session()
lua.execute(r'''
startBindings(); OwlUIBindingMode.resetButton:OnClick()
assert(#bindingWrites==0 and bindings["1"]=="ACTIONBUTTON1","reset must remain staged")
stopBindings(false)
assert(bindings["1"]=="ACTIONBUTTON1" and bindings["SHIFT-Q"]=="MULTIACTIONBAR1BUTTON4")
MultiBarBottomLeft:Hide()
startBindings(); OwlUIBindingMode.resetButton:OnClick(); stopBindings(true)
assert(not bindings["1"] and not bindings.NUMPAD1 and not bindings["SHIFT-Q"])
assert(bindings.Q=="STRAFELEFT" and bindings.MOUSEWHEELDOWN=="CAMERAZOOMOUT"
    and bindings.Z=="CLICK Other:LeftButton","reset must preserve movement, camera and other addons")
''')

lua = session(1)
lua.execute(r'''
nativeBonusVisible(true)
BonusActionButton8:Hide()
startBindings(); hover("BonusActionButton8"); key("F"); stopBindings(true)
assert(bindings.F=="ACTIONBUTTON8" and saves[1]==1,"forms must share native primary commands and current profile")
''')

lua = session()
lua.execute(r'''
combat=true
OwlUIBindingOptionsPanel.bindButton:OnClick()
assert(not OwlUIBindingMode:IsShown() and #bindingWrites==0)
combat=false
startBindings(); hover("ActionButton1"); key("F")
combat=true; dispatch("PLAYER_REGEN_DISABLED")
assert(not OwlUIBindingMode:IsShown() and not OwlUIBindingMode.keyboard and #bindingWrites==0)
combat=false
startBindings(); hover("ActionButton1"); key("F")
setVehicleUI(true); dispatch("UNIT_ENTERED_VEHICLE","player")
assert(not OwlUIBindingMode:IsShown() and #bindingWrites==0)
setVehicleUI(false)
startBindings(); hover("ActionButton1"); key("F")
bindings.F="JUMP"; dispatch("UPDATE_BINDINGS")
assert(not OwlUIBindingMode:IsShown() and bindings.F=="JUMP" and #bindingWrites==0)
startBindings(); hover("ActionButton1"); key("E")
bindingProfile=1
OwlUIBindingMode.saveButton:OnClick()
assert(#bindingWrites==0 and #saves==0,"profile changes cannot overwrite the wrong binding set")
''')

lua = session()
lua.execute(r'''
startBindings(); hover("ActionButton1"); key("Q"); key("F")
rejectKey,rejectCommand="Q","ACTIONBUTTON1"
OwlUIBindingMode.saveButton:OnClick()
assert(bindings.Q=="STRAFELEFT" and not bindings.F and bindings["1"]=="ACTIONBUTTON1"
    and bindings.NUMPAD1=="ACTIONBUTTON1" and bindings.Z=="CLICK Other:LeftButton",
    "failed SetBinding must restore all touched keys to the entry snapshot")
assert(#saves==0 and OwlUIBindingMode:IsShown(),"a failed commit must not save a partial profile")
stopBindings(false)
''')
lua = session()
lua.execute(r'''
startBindings(); hover("ActionButton1"); key("Z"); key("Q")
rejectKey,rejectCommand="Q","ACTIONBUTTON1"
OwlUIBindingMode.saveButton:OnClick()
assert(bindings.Z=="CLICK Other:LeftButton" and bindings.Q=="STRAFELEFT" and #saves==0,
    "rollback must restore touched dynamic commands omitted by GetNumBindings")
stopBindings(false)
startBindings(); hover("ActionButton1"); key("Z")
local writes=#bindingWrites
bindings.Z="CLICK Another:LeftButton"
OwlUIBindingMode.saveButton:OnClick()
assert(#bindingWrites==writes and bindings.Z=="CLICK Another:LeftButton",
    "validate touched dynamic keys even without UPDATE_BINDINGS")
''')
print("PASS: native Owl UI options, hover capture, staged bindings, aliases, modifiers/mouse, cancellation, profiles and rollback.")
