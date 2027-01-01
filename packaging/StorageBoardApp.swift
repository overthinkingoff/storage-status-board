import AppKit
import Foundation
import WebKit
import QuartzCore

func inCorner(_ p:NSPoint,_ f:NSRect)->Bool {
    p.x>=f.maxX-12 && p.x<=f.maxX && p.y>=f.maxY-10 && p.y<=f.maxY
}
func panelFrame(_ safe:NSRect)->NSRect {
    let w=max(1,min(460,safe.width-12)),h=max(1,min(700,safe.height-12))
    return NSRect(x:safe.maxX-w-6,y:safe.maxY-h-6,width:w,height:h)
}
func insidePanel(_ p:NSPoint,_ f:NSRect,_ screen:NSRect)->Bool {
    f.insetBy(dx:-6,dy:-6).contains(p) || (p.x>=f.minX && p.x<=screen.maxX && p.y>=f.maxY && p.y<=screen.maxY)
}
func shouldHide(_ hovered:Bool,_ pinned:Bool,_ inside:Bool)->Bool {hovered && !pinned && !inside}

final class BoardPanel:NSPanel {
    override var canBecomeKey:Bool {true}
    override var canBecomeMain:Bool {false}
    var escape:(()->Void)?
    override func cancelOperation(_ sender:Any?){escape?()}
}
final class BoardApp: NSObject, NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate,WKScriptMessageHandler {
    var panel:BoardPanel!
    var web:WKWebView!
    var pinButton:NSButton!
    var statusItem:NSStatusItem!
    var child:Process?
    var readyURL:URL?
    var out=Data()
    var qa=false
    var qaOutput:URL?
    var stopped=false
    var open=false
    var pinned=false
    var hovered=false
    var hiding=false
    var suppressed=false
    var cornerSince:Date?
    var outsideSince:Date?
    var screenRect:NSRect?
    var targetRect:NSRect?
    var pointerTimer:Timer?
    var loads=0
    var qaStage=0

    func applicationDidFinishLaunching(_ notification:Notification) {
        qa=CommandLine.arguments.contains("--qa-demo")
        if let i=CommandLine.arguments.firstIndex(of:"--qa-output"),CommandLine.arguments.count>i+1 {qaOutput=URL(fileURLWithPath:CommandLine.arguments[i+1])}
        NSApp.setActivationPolicy(qa ? .accessory:.regular)
        let config=WKWebViewConfiguration();config.websiteDataStore = .nonPersistent()
        config.userContentController.add(self,name:"boardEscape")
        let escapeScript="document.addEventListener('keydown',function(e){if(e.key==='Escape'){e.preventDefault();window.webkit.messageHandlers.boardEscape.postMessage('close');}});"
        config.userContentController.addUserScript(WKUserScript(source:escapeScript,injectionTime:.atDocumentStart,forMainFrameOnly:true))
        if qa {config.userContentController.addUserScript(WKUserScript(source:"window.qaFetchCount=0;const oldFetch=window.fetch;window.fetch=function(){window.qaFetchCount++;return oldFetch.apply(this,arguments)};",injectionTime:.atDocumentStart,forMainFrameOnly:true))}
        web=WKWebView(frame:.zero,configuration:config);web.navigationDelegate=self
        panel=BoardPanel(contentRect:NSRect(x:0,y:0,width:460,height:700),styleMask:[.titled,.closable,.nonactivatingPanel,.fullSizeContentView],backing:.buffered,defer:false)
        panel.title="저장장치 상태판";panel.delegate=self;panel.isReleasedWhenClosed=false
        panel.titlebarAppearsTransparent=true;panel.isFloatingPanel=true;panel.level = .floating
        panel.hidesOnDeactivate=false;panel.collectionBehavior=[.canJoinAllSpaces,.fullScreenAuxiliary,.transient]
        panel.standardWindowButton(.closeButton)?.isHidden=true
        panel.escape={[weak self] in self?.hidePanel()}
        let outer=NSStackView();outer.orientation = .vertical;outer.alignment = .leading;outer.spacing=0
        outer.translatesAutoresizingMaskIntoConstraints=false;panel.contentView!.addSubview(outer)
        NSLayoutConstraint.activate([outer.leadingAnchor.constraint(equalTo:panel.contentView!.leadingAnchor),outer.trailingAnchor.constraint(equalTo:panel.contentView!.trailingAnchor),outer.topAnchor.constraint(equalTo:panel.contentView!.topAnchor,constant:25),outer.bottomAnchor.constraint(equalTo:panel.contentView!.bottomAnchor)])
        let row=NSStackView();row.orientation = .horizontal;row.spacing=8;row.edgeInsets=NSEdgeInsets(top:4,left:12,bottom:4,right:12)
        pinButton=NSButton(checkboxWithTitle:"고정",target:self,action:#selector(togglePin));pinButton.font = .systemFont(ofSize:15,weight:.medium);pinButton.setAccessibilityLabel("상태판 고정")
        let close=NSButton(title:"닫기",target:self,action:#selector(closePanel));close.font = .systemFont(ofSize:15,weight:.medium)
        row.addArrangedSubview(pinButton);row.addArrangedSubview(NSView());row.addArrangedSubview(close)
        outer.addArrangedSubview(row);row.widthAnchor.constraint(equalTo:outer.widthAnchor).isActive=true
        outer.addArrangedSubview(web);web.widthAnchor.constraint(equalTo:outer.widthAnchor).isActive=true
        web.setContentHuggingPriority(.defaultLow,for:.vertical)
        let appMenu=NSMenu(),item=NSMenuItem();appMenu.addItem(item);let sub=NSMenu()
        let show=NSMenuItem(title:"상태판 열기",action:#selector(togglePanel),keyEquivalent:"o");show.target=self;sub.addItem(show)
        sub.addItem(withTitle:"저장장치 상태판 종료",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q");item.submenu=sub;NSApp.mainMenu=appMenu
        if !qa {
            statusItem=NSStatusBar.system.statusItem(withLength:NSStatusItem.variableLength)
            statusItem.button?.title="💾";statusItem.button?.target=self;statusItem.button?.action=#selector(togglePanel)
            statusItem.button?.toolTip="상태판 열기 또는 오른쪽 위 모서리"
            pointerTimer=Timer(timeInterval:0.10,repeats:true){[weak self] _ in self?.trackPointer()}
            RunLoop.main.add(pointerTimer!,forMode:.common)
            if let screen=NSScreen.main {showPanel(on:screen,hover:false)}
        }else{open=true}
        blank("로컬 상태판 준비 중…")
        start()
    }
    func blank(_ message:String){web.stopLoading();web.loadHTMLString("<meta charset='utf-8'><body style='font:18px -apple-system;padding:26px'>"+message+"</body>",baseURL:nil)}
    func pythonPath()->String? {
        let fm=FileManager.default
        for path in ["/opt/homebrew/bin/python3","/usr/local/bin/python3","/usr/bin/python3"] where fm.isExecutableFile(atPath:path) {
            if path=="/usr/bin/python3"{
                let p=Process();p.executableURL=URL(fileURLWithPath:"/usr/bin/xcode-select");p.arguments=["-p"];p.standardOutput=FileHandle.nullDevice;p.standardError=FileHandle.nullDevice
                do{try p.run();p.waitUntilExit();if p.terminationStatus != 0{continue}}catch{continue}
            }
            return path
        }
        return nil
    }
    func start(){
        guard let python=pythonPath(),let resources=Bundle.main.resourceURL else{fail("Python 3.10 이상을 먼저 설치해야 합니다.");return}
        let script=resources.appendingPathComponent("board/dashboard.py")
        let p=Process(),pipe=Pipe()
        p.executableURL=URL(fileURLWithPath:python);p.currentDirectoryURL=script.deletingLastPathComponent()
        p.arguments=["-B","-E","-s",script.path,"--port","0"]+(qa ? ["--demo"]:[])
        p.standardOutput=pipe;p.standardError=FileHandle.nullDevice
        pipe.fileHandleForReading.readabilityHandler={[weak self] handle in
            let data=handle.availableData;if data.isEmpty{handle.readabilityHandler=nil;return}
            DispatchQueue.main.async{self?.receive(data)}
        }
        p.terminationHandler={[weak self] _ in DispatchQueue.main.async{guard let self=self,!self.stopped else{return};self.fail("로컬 상태판이 종료되었습니다. Python 버전과 실행 환경을 확인하세요.")}}
        child=p
        do{try p.run()}catch{fail("Python 실행에 실패했습니다.");return}
        DispatchQueue.main.asyncAfter(deadline:.now()+10){[weak self] in if let self=self,self.readyURL==nil{self.fail("로컬 상태판 시작 시간 초과.")}}
    }
    func receive(_ bytes:Data){
        guard readyURL==nil,!stopped,out.count<16384 else{return};out.append(bytes)
        guard let text=String(data:out,encoding:.utf8),let m=text.range(of:"http://127\\.0\\.0\\.1:[0-9]{1,5}/",options:.regularExpression),let url=URL(string:String(text[m])),let port=url.port,(1024...65535).contains(port) else{return}
        readyURL=url;if open{loadBoard()}
    }
    func loadBoard(){guard open,let url=readyURL else{return};loads += 1;web.load(URLRequest(url:url,cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:25))}
    func webView(_ webView:WKWebView,decidePolicyFor action:WKNavigationAction,decisionHandler:@escaping(WKNavigationActionPolicy)->Void){
        guard let u=action.request.url else{decisionHandler(.cancel);return}
        if u.scheme=="about"{decisionHandler(.allow);return}
        decisionHandler(open && u.scheme=="http" && u.host=="127.0.0.1" && u.port==readyURL?.port && u.user==nil && u.password==nil ? .allow:.cancel)
    }
    func userContentController(_ controller:WKUserContentController,didReceive message:WKScriptMessage){
        let origin=message.frameInfo.securityOrigin
        guard message.name=="boardEscape",message.frameInfo.isMainFrame,origin.protocol=="http",origin.host=="127.0.0.1",origin.port==readyURL?.port,message.body as? String=="close" else{return}
        hidePanel()
    }
    @objc func togglePin(){pinned=pinButton.state == .on;outsideSince=nil}
    @objc func closePanel(){hidePanel()}
    @objc func togglePanel(){
        if open{hidePanel();return}
        let p=NSEvent.mouseLocation
        if let screen=NSScreen.screens.first(where:{$0.frame.contains(p)}) ?? NSScreen.main{showPanel(on:screen,hover:false)}
    }
    func showPanel(on screen:NSScreen,hover:Bool){
        guard !open,!hiding else{return}
        let target=panelFrame(screen.visibleFrame),start=NSRect(x:screen.frame.maxX+2,y:target.minY,width:target.width,height:target.height)
        open=true;hovered=hover;pinned=false;pinButton.state = .off;outsideSince=nil;screenRect=screen.frame;targetRect=target
        let reduce=NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
        panel.setFrame(reduce ? target:start,display:true);panel.orderFrontRegardless()
        if !reduce{NSAnimationContext.runAnimationGroup{ctx in ctx.duration=0.26;ctx.timingFunction=CAMediaTimingFunction(name:.easeOut);panel.animator().setFrame(target,display:true)}}
        if readyURL != nil{loadBoard()}else{blank("로컬 상태판 준비 중…")}
    }
    func hidePanel(){
        guard open,!hiding else{return}
        open=false;hovered=false;pinned=false;pinButton.state = .off;suppressed=true;cornerSince=nil;outsideSince=nil
        // Stop pending page requests and destroy the page (expanded cards and values are not carried over).
        blank("다시 열면 새로 확인합니다.")
        let finish={[weak self] in guard let self=self else{return};self.panel.orderOut(nil);self.hiding=false;self.targetRect=nil}
        if qa || NSWorkspace.shared.accessibilityDisplayShouldReduceMotion || !panel.isVisible{finish();return}
        hiding=true
        let end=NSRect(x:(screenRect?.maxX ?? panel.frame.maxX)+2,y:panel.frame.minY,width:panel.frame.width,height:panel.frame.height)
        NSAnimationContext.runAnimationGroup({ctx in ctx.duration=0.20;ctx.timingFunction=CAMediaTimingFunction(name:.easeIn);panel.animator().setFrame(end,display:true)},completionHandler:finish)
    }
    func trackPointer(){
        let p=NSEvent.mouseLocation,corner=NSScreen.screens.first(where:{inCorner(p,$0.frame)})
        if corner==nil{suppressed=false;cornerSince=nil}
        if hiding{return}
        if open{
            if let target=targetRect,let screen=screenRect,shouldHide(hovered,pinned,insidePanel(p,target,screen)||corner != nil){
                if outsideSince==nil{outsideSince=Date()}
                if Date().timeIntervalSince(outsideSince!)>=0.20{hidePanel()}
            }else{outsideSince=nil}
            return
        }
        guard !suppressed,let screen=corner else{return}
        if cornerSince==nil{cornerSince=Date()}
        if Date().timeIntervalSince(cornerSince!)>=0.35{showPanel(on:screen,hover:true);cornerSince=nil}
    }
    func webView(_ webView:WKWebView,didFinish navigation:WKNavigation!){
        if qa,open,web.url?.port==readyURL?.port,readyURL != nil{verifyDemo(tries:30)}
    }
    func verifyDemo(tries:Int){
        let js="({mode:document.querySelector('#mode')?.textContent||'',cards:document.querySelectorAll('.card').length,fetch:location.hostname,requests:window.qaFetchCount||0,expanded:document.querySelectorAll('.card[open]').length})"
        web.evaluateJavaScript(js){[weak self] result,_ in
            guard let self=self,self.open else{return}
            if let m=result as? [String:Any],let cards=m["cards"] as? Int,cards>=4,(m["mode"] as? String)?.contains("합성 예시")==true,m["fetch"] as? String=="127.0.0.1",m["requests"] as? Int==1,m["expanded"] as? Int==0 {
                if self.qaStage==0{
                    self.qaStage=1
                    self.web.evaluateJavaScript("document.querySelector('.card summary').click();document.querySelectorAll('.card[open]').length"){result,_ in
                        guard result as? Int==1 else{self.finishQA(2);return}
                        self.pinButton.state = .on;self.togglePin()
                        guard self.pinned,!shouldHide(true,self.pinned,false) else{self.finishQA(2);return}
                        self.hidePanel()
                        guard !self.open,!self.pinned,self.loads==1 else{self.finishQA(2);return}
                        // QA reopens the same hidden candidate without touching the actual desktop.
                        DispatchQueue.main.asyncAfter(deadline:.now()+0.15){self.open=true;self.loadBoard()}
                    }
                }else if self.qaStage==1{
                    let receipt:[String:Any]=["status":"PASS","cards":cards,"loopback":true,"external_device_queries":false,"open_count":self.loads,"requests_per_open":1,"pin_prevents_exit":true,"reopen_collapsed":true,"physical_hover_test":false]
                    if let output=self.qaOutput,let d=try? JSONSerialization.data(withJSONObject:receipt,options:.prettyPrinted){try? d.write(to:output)}
                    self.finishQA(0)
                }
            }else if tries>0{DispatchQueue.main.asyncAfter(deadline:.now()+0.2){self.verifyDemo(tries:tries-1)}}else{self.finishQA(2)}
        }
    }
    func fail(_ message:String){if qa{finishQA(2)}else if open{blank(message)}}
    func finishQA(_ status:Int){stop();exit(Int32(status))}
    func stop(){stopped=true;pointerTimer?.invalidate();web?.stopLoading();if let p=child,p.isRunning{p.terminate();if qa{p.waitUntilExit()}}}
    func windowShouldClose(_ sender:NSWindow)->Bool{hidePanel();return false}
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool)->Bool{if !open,let s=NSScreen.main{showPanel(on:s,hover:false)};return false}
    func applicationWillTerminate(_ notification:Notification){stop()}
}
func selfTest(){
 let s=NSRect(x:0,y:0,width:1440,height:900),f=panelFrame(s)
 precondition(f.width==460 && f.height==700)
 precondition(inCorner(NSPoint(x:1439,y:899),s))
 precondition(!inCorner(NSPoint(x:1400,y:899),s))
 precondition(insidePanel(NSPoint(x:f.midX,y:f.midY),f,s))
 precondition(!insidePanel(NSPoint(x:f.minX-25,y:f.midY),f,s))
 precondition(shouldHide(true,false,false))
 precondition(!shouldHide(true,true,false))
 precondition(!shouldHide(true,false,true))
 precondition(!shouldHide(false,false,false))
 print("9/9 hover geometry, pin and exit policy PASS")
}
if CommandLine.arguments.contains("--self-test"){selfTest()}
else{let app=NSApplication.shared;let controller=BoardApp();app.delegate=controller;app.run()}
