#!/usr/bin/env python3
"""Applyr desktop window: runs server.py in a thread and shows it in a frameless native window.
The window draws its own traffic lights and title bar, so there is no second frame."""
import threading, time, webview
from http.server import ThreadingHTTPServer
import server

class Api:  # called from the in-app traffic lights
    def close(self): win.destroy()
    def minimize(self): win.minimize()
    def zoom(self): win.toggle_fullscreen()

port = server.CFG.get("port", 8790)
def serve():  # if another copy owns the port, use it, and take over once it quits
    while True:
        try: ThreadingHTTPServer(("127.0.0.1", port), server.H).serve_forever()
        except OSError: time.sleep(2)
threading.Thread(target=serve, daemon=True).start()
webview.settings["DRAG_REGION_SELECTOR"] = ".bar,.bl,.br,.obt"
webview.settings["DRAG_REGION_DIRECT_TARGET_ONLY"] = True  # clicks on tabs and buttons stay clicks
win = webview.create_window("Applyr", f"http://127.0.0.1:{port}", js_api=Api(), frameless=True, easy_drag=False,
                            width=1300, height=820, min_size=(900, 600), background_color="#0a0a0b")
def dock_icon():  # the process is python, so swap its rocket for ours
    from AppKit import NSApplication, NSImage
    NSApplication.sharedApplication().setApplicationIconImage_(NSImage.alloc().initWithContentsOfFile_(str(server.ROOT / "icon.png")))
# macos kills the page's web process under memory pressure or after sleep; pywebview then shows only the black
# background forever. reload when that happens
import objc
from webview.platforms.cocoa import BrowserView
def reload_dead(self, wv):
    print("web process died, reloading", flush=True); wv.reload()  # must return None: it's a void objc method
objc.classAddMethods(BrowserView.BrowserDelegate, [objc.selector(reload_dead, selector=b"webViewWebContentProcessDidTerminate:", signature=b"v@:@")])
webview.start(dock_icon)
