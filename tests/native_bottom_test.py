"""Native bottom UI placement without replacing game controls or their data."""
from unit_frames_config_test import new_session, finish_loading


lua = new_session()
lua.execute(r'''
units.player.level = 78
originalBottom = {}
for _, name in ipairs(nativeBottomNames) do
    local b = _G[name]
    originalBottom[name] = {parent=b:GetParent(),click=b.OnClick,width=b.width,height=b.height}
end
local oldXPUpdate = MainMenuExpBar_Update
function MainMenuExpBar_Update() oldXPUpdate(); nativeXPUpdated=true end
''')
finish_loading(lua)
lua.execute(r'''
local row = assert(panel("player").bottomInterface, "the native bottom interface must be arranged")
function bottomAnchor(frame,point,owner,relative,x,y)
    local p,r,a,dx,dy = frame:GetPoint()
    assert(p==point and r==owner and a==relative and dx==x and dy==y,"wrong native bottom anchor")
    assert(frame:GetNumPoints()==1)
end
function checkBottomMenu(y)
    bottomAnchor(row,"BOTTOMRIGHT",UIParent,"BOTTOMRIGHT",0,y)
    bottomAnchor(MainMenuBarBackpackButton,"BOTTOMRIGHT",row,"BOTTOMRIGHT",0,0)
    local names = {}
    for _,name in ipairs(nativeBottomNames) do names[#names+1]=name end
    if CollectionsMicroButton and CollectionsMicroButton:IsShown() then table.insert(names,9,"CollectionsMicroButton") end
    for i=1,#names-1 do
        local width=names[i]=="CollectionsMicroButton" and 28 or originalBottom[names[i]].width
        bottomAnchor(_G[names[i]],"BOTTOMLEFT",_G[names[i+1]],"BOTTOMLEFT",-width-4,0)
    end
    for name, old in pairs(originalBottom) do
        local b = _G[name]
        assert(b:GetParent()==old.parent and b.OnClick==old.click and b.width==old.width and b.height==old.height,
            "native menu and bag handlers, parents and sizes must remain intact")
    end
end
bottomAnchor(MainMenuExpBar,"BOTTOM",UIParent,"BOTTOM",0,0)
assert(MainMenuExpBar.width==1024 and MainMenuExpBar.height==13 and MainMenuExpBar.value==25)
assert(MainMenuExpBar:IsShown() and not ReputationWatchBar:IsShown() and nativeXPUpdated)
checkBottomMenu(13)
-- WCollections adds BOTTOMLEFT without clearing Owl's existing anchors. Opposed
-- left/right constraints change the resolved width in the actual frame engine.
local nativeSetPoint = CharacterMicroButton.SetPoint
CharacterMicroButton.SetPoint = function(self,point,...)
    if point=="BOTTOMLEFT" then
        for i=1,self:GetNumPoints() do
            if self:GetPoint(i)=="BOTTOMRIGHT" then self.width=600 end
        end
    end
    nativeSetPoint(self,point,...)
end
for i=1,3 do
    CharacterMicroButton:SetPoint("BOTTOMLEFT",MainMenuBarArtFrame,"BOTTOMLEFT",545,2)
    UpdateMicroButtons()
    assert(CharacterMicroButton:GetWidth()==28 and CharacterMicroButton:GetHeight()==58,
        "WCollections reanchoring must not stretch the character information button")
    checkBottomMenu(13)
end
CharacterMicroButton.SetPoint = nativeSetPoint
CharacterMicroButton:SetWidth(600)
UpdateMicroButtons()
assert(CharacterMicroButton:GetWidth()==28,"an already stretched menu button must recover its native width")
checkBottomMenu(13)
for _,name in ipairs({"MainMenuBarLeftEndCap","MainMenuBarRightEndCap","MainMenuBarTexture0",
    "MainMenuBarTexture3","BonusActionBarTexture0","BonusActionBarTexture1","MainMenuBarPageNumber",
    "MainMenuBarMaxLevelBar","ShapeshiftBarLeft","ShapeshiftBarRight","SlidingActionBarTexture0"}) do
    assert(_G[name]:GetAlpha()==0,"bottom artwork must stay invisible: "..name)
end
assert(MainMenuBar:IsShown() and MainMenuBarArtFrame:IsShown(),"do not hide parents of working actions")
assert(MainMenuBar.mouse==false and BonusActionBarFrame.mouse==false and ActionBarUpButton.mouse==false)
bottomAnchor(ShapeshiftBarFrame,"BOTTOMLEFT",panel("player").actionBars.main,"BOTTOMLEFT",-305.5,0)
assert(ShapeshiftBarFrame.width==200 and ShapeshiftBarFrame.height==30)
for i=1,10 do
    local b = _G["ShapeshiftButton"..i]
    bottomAnchor(b,"TOPLEFT",ShapeshiftBarFrame,"TOPLEFT",(i-1)*34,0)
    assert(b.width==30 and b.height==30 and b.id==i and b:GetParent()==ShapeshiftBarFrame)
end
watchedFaction="Оргриммар"; repValue=987
combat=true
ReputationWatchBar_Update()
assert(ReputationWatchBar:IsShown() and not MainMenuExpBar:IsShown() and not ExhaustionTick:IsShown())
assert(ReputationWatchStatusBar.value==987 and ReputationWatchStatusBarText.text==watchedFaction)
assert(ReputationWatchBar.height==13 and ReputationWatchStatusBar.height==13)
bottomAnchor(ReputationWatchBar,"BOTTOM",UIParent,"BOTTOM",0,0)
checkBottomMenu(13)
watchedFaction=nil; xpValue=67
ReputationWatchBar_Update()
assert(MainMenuExpBar:IsShown() and MainMenuExpBar.value==67 and not ReputationWatchBar:IsShown())
units.player.level=80
ReputationWatchBar_Update()
assert(not MainMenuExpBar:IsShown() and not ReputationWatchBar:IsShown())
checkBottomMenu(0)
watchedFaction="Оргриммар"
ReputationWatchBar_Update()
checkBottomMenu(13)
combat=false
-- WCollections may load late, and its own setup ends with UpdateMicroButtons.
CollectionsMicroButton=nativeBottomButton("CollectionsMicroButton",28,58)
local collectionClick=CollectionsMicroButton.OnClick
UpdateMicroButtons()
checkBottomMenu(13)
assert(CollectionsMicroButton.OnClick==collectionClick)
CollectionsMicroButton:Hide(); UpdateMicroButtons()
checkBottomMenu(13)
CollectionsMicroButton:Show(); UpdateMicroButtons()
checkBottomMenu(13)
MainMenuBar_UpdateKeyRing(); UIParent_ManageFramePositions()
checkBottomMenu(13)
assert(ShapeshiftBarLeft:GetAlpha()==0)
numForms=3; ShapeshiftBar_Update()
assert(ShapeshiftBarFrame.width==98 and ShapeshiftButton3:IsShown() and not ShapeshiftButton4:IsShown())
bottomAnchor(ShapeshiftButton1,"TOPLEFT",ShapeshiftBarFrame,"TOPLEFT",0,0)
combat=true; numForms=1; ShapeshiftBar_Update()
assert(ShapeshiftBarFrame.width==98,"protected form geometry must wait for combat to end")
combat=false; dispatch("PLAYER_REGEN_ENABLED")
assert(ShapeshiftBarFrame.width==30)
numForms=0; ShapeshiftBar_Update()
assert(not ShapeshiftBarFrame:IsShown(),"no fake stance bar for classes without forms")
setVehicleUI(true); VehicleMenuBar_MoveMicroButtons()
assert(CharacterMicroButton:GetParent()==VehicleMenuBar)
bottomAnchor(CharacterMicroButton,"BOTTOMLEFT",VehicleMenuBar,"BOTTOMLEFT",552,2)
setVehicleUI(false); VehicleMenuBar_MoveMicroButtons()
checkBottomMenu(13)
local count=created_frame_count()
UpdateMicroButtons(); ReputationWatchBar_Update(); UIParent_ManageFramePositions()
assert(created_frame_count()==count,"native refreshes must reuse existing layout frames")
''')
print("PASS: native bottom XP/reputation, menu/bags/late collections, decorations, forms, combat deferral and vehicle return.")
