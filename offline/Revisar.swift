import Foundation
import AppKit
import WebKit

final class Review: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKScriptMessageHandler, WKUIDelegate {
    var window:NSWindow!
    var browser:WKWebView!
    let checking=CommandLine.arguments.contains("--check-playback")
    var reference:String?
    var started=false
    var success=false
    func applicationDidFinishLaunching(_ n:Notification) {
        guard let html=Bundle.main.url(forResource:"lista",withExtension:"html"),
              var source=try? String(contentsOf:html,encoding:.utf8),
              let bid=Bundle.main.bundleIdentifier,let origin=URL(string:"https://"+bid+"/") else { NSApp.terminate(nil);return }
        reference = Bundle.main.object(forInfoDictionaryKey: "ReviewReference") as? String
        guard reference != nil else { NSApp.terminate(nil);return }
        let cfg=WKWebViewConfiguration()
        cfg.mediaTypesRequiringUserActionForPlayback=[]
        cfg.preferences.isElementFullscreenEnabled=true
        cfg.userContentController.add(self,name:"review")
        if checking {
            cfg.websiteDataStore = .nonPersistent()
            source=source.replacingOccurrences(of:"</body>",with:"""
            <script>
            addEventListener("message", e=>{
                if(!['https://www.youtube-nocookie.com','https://www.youtube.com'].includes(e.origin)) return;
                try { let d=JSON.parse(e.data);if(d.event==='onError'||d.event==='onReady'||d.event==='onStateChange'||d.info?.playerState===1) window.webkit.messageHandlers.review.postMessage({op:'check',text:d.event+' '+(d.info?.playerState??d.info??'')}); }catch{}
            })
            setTimeout(()=>{
              document.querySelector('article button.play')?.click()
              let f=document.querySelector('#stage iframe')
              if(!f)return
              let u=new URL(f.src);u.searchParams.set("enablejsapi","1");u.searchParams.set("origin",location.origin);u.searchParams.set('mute','1'); f.src=u.toString()
              window.webkit.messageHandlers.review.postMessage({op:'check',text:'host '+location.origin})
              let c=0;setInterval(()=>{if(c++>45)return;f.contentWindow.postMessage(JSON.stringify({event:"listening",id:"probe"}),"https://www.youtube-nocookie.com");for(let name of ['onError','onReady','onStateChange'])f.contentWindow.postMessage(JSON.stringify({event:"command",func:"addEventListener",args:[name],id:"probe"}),"https://www.youtube-nocookie.com")},300);
            },300);
            </script></body>
            """)
        }
        let menu=NSMenu(), top=NSMenuItem(), edit=NSMenuItem(), appMenu=NSMenu(), editMenu=NSMenu(title:"Editar")
        appMenu.addItem(withTitle:"Sair",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        top.submenu=appMenu;menu.addItem(top)
        for (name,cmd,key) in [("Desfazer","undo:","z"),("Recortar","cut:","x"),("Copiar","copy:","c"),("Colar","paste:","v"),("Selecionar tudo","selectAll:","a")] {editMenu.addItem(withTitle:name, action:Selector(cmd), keyEquivalent:key)}
        edit.submenu=editMenu;menu.addItem(edit);NSApp.mainMenu=menu
        browser=WKWebView(frame:NSRect(x:0,y:0,width:1160,height:780),configuration:cfg)
        browser.navigationDelegate=self;browser.uiDelegate=self
        window=NSWindow(contentRect:browser.frame,styleMask:[.titled,.closable,.resizable,.miniaturizable],backing:.buffered,defer:false)
        window.title="Revisar vídeos"
        window.contentView=browser;window.minSize=NSSize(width:460,height:550);window.center()
        if checking {window.orderBack(nil)} else {window.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)}
        browser.loadHTMLString(source,baseURL:origin)
        if checking {DispatchQueue.main.asyncAfter(deadline:.now()+14){self.testDone()}}
    }
    func testDone() {
        if !success { print("no confirmed playback") }
        NSApp.terminate(nil)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool {true}
    private func openInBrowser(_ url:URL) {
        guard !checking, url.scheme=="https",let host=url.host,["youtube.com","www.youtube.com","youtu.be","photos.google.com","www.youtube-nocookie.com"].contains(host) else {return}
        let ws=NSWorkspace.shared
        if let dest=ws.urlForApplication(withBundleIdentifier:"com.google.Chrome") {
            ws.open([url],withApplicationAt:dest,configuration:NSWorkspace.OpenConfiguration())
        } else { ws.open(url) }
    }
    func webView(_ webView:WKWebView, decidePolicyFor action:WKNavigationAction, decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        if action.targetFrame?.isMainFrame==false {decisionHandler(.allow);return}
        if !started,action.targetFrame?.isMainFrame==true {started=true;decisionHandler(.allow);return}
        if action.navigationType == .linkActivated,let u=action.request.url {openInBrowser(u)}
        decisionHandler(.cancel)
    }
    func userContentController(_ userContentController:WKUserContentController,didReceive message:WKScriptMessage) {
        guard message.frameInfo.isMainFrame,let d=message.body as? [String:String],let op=d["op"],let text=d["text"],text.utf8.count<=32*1024*1024 else{return}
        if checking {
            guard op=="check" else{return}
            print(text.prefix(85))
            if text=="infoDelivery 1" || text=="onStateChange 1" {if !success{success=true;DispatchQueue.main.asyncAfter(deadline:.now()+0.6){self.testDone()}}}
            return
        }
        if op=="open",let url=URL(string:text) {openInBrowser(url)}
        if op=="copy" {let board=NSPasteboard.general;board.clearContents();board.setString(text,forType:.string)}
        if op=="save",let data=text.data(using:.utf8),let json=try? JSONSerialization.jsonObject(with:data) as? [String:Any],let ref=json["referencia"] as? String,ref==reference,let part=json["parte"] as? Int {
            let panel=NSSavePanel();panel.nameFieldStringValue=String(format:"decisoes-youtube-%02d.json",part)
            panel.directoryURL=FileManager.default.urls(for:.downloadsDirectory,in:.userDomainMask).first
            panel.beginSheetModal(for:window){ resp in
                guard resp == .OK,let url=panel.url else{return}
                do {try data.write(to:url,options:.atomic);self.browser.evaluateJavaScript("note('Decisões salvas.')")}
                catch {self.browser.evaluateJavaScript("note('Falha ao salvar. Use Copiar escolhas.')")}
            }
        }
    }
}
let app=NSApplication.shared, delegate=Review()
app.setActivationPolicy(delegate.checking ? .accessory : .regular)
app.delegate=delegate
app.run()
