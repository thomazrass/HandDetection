import AppKit

// python sends the panel position as fractions of the camera frame
struct HUD: Decodable {
    let x, y: Double
    // the app wheel uses the app list and pinch offsets while the volume dial uses angle and level
    let apps, paths: [String]?
    let dx, dy: Double?
    let selected: Int?
    let angle: Double?
    let level: Int?
}

final class Dial: NSView {
    var state: HUD?
    var icons = [String: NSImage]()

    // center the label and truncate long app names to fit the hub
    func label(_ text: String, y: CGFloat, size: CGFloat) {
        let style = NSMutableParagraphStyle()
        style.alignment = .center
        style.lineBreakMode = .byTruncatingTail
        (text as NSString).draw(in: NSRect(x: 85, y: y, width: 130, height: size * 1.5),
            withAttributes: [
                .font: NSFont.systemFont(
                    ofSize: size, 
                    weight: .semibold
                    ),
                .foregroundColor: NSColor.white,
                .paragraphStyle: style
                ])
    }

    override func draw(_ dirtyRect: NSRect) {

        // clear previous frame to avoid ghosting when the panel moves across the screen
        NSColor.clear.setFill()
        bounds.fill(using: .copy)

        //check whether state exists
        guard let s = state 
        else { return }

        let center = NSPoint(x: 150, y: 150)
        NSColor(white: 0.07, alpha: 0.90).setFill()
        let radius: CGFloat = s.apps == nil ? 99 : 72

        // insetBy() shrinks the drawing rectangle from all sides
        // an oval drawn inside a square produces a circle
        NSBezierPath(ovalIn: bounds.insetBy(dx: 150-radius, dy: 150-radius)).fill()

        if let apps = s.apps {

            // place six sectors clockwise from the top with four degrees between neighboring edges
            for (i, name) in apps.enumerated() {

                // split the circle into 6 wedges
                let angle = 90.0 - Double(i) * 60
                let wedge = NSBezierPath()

                // trace the outer and inner arcs in opposite directions to leave the hub open
                wedge.appendArc(withCenter: center, radius: 146, startAngle: angle-28, endAngle: angle+28)
                wedge.appendArc(withCenter: center, radius: 76, startAngle: angle+28, endAngle: angle-28, clockwise: true)
                wedge.close()

                // python chooses the sector using the same gesture logic as the webcam preview
                (s.selected == i ?
                    NSColor.systemBlue : 
                    NSColor(white: 0.1, alpha: 0.92)).setFill()
                wedge.fill()
                NSColor(white: 1, alpha: 0.35).setStroke()
                wedge.stroke()
                
                // convert degrees to radians and center each icon halfway between the two arcs
                let a = angle * .pi / 180
                let rect = NSRect(x: 124+111*cos(a), y: 124+111*sin(a), width: 52, height: 52)

                // cache native icons so moving the pinch does not trigger repeated file lookups
                if icons[name] == nil {
                    let ws = NSWorkspace.shared
                    let path = s.paths?[i] ?? ""
                    icons[name] = ws.icon(forFile: path)
                }
                icons[name]?.draw(in: rect)
            }

            label(s.selected.map { apps[$0] } ?? "Choose app", y: 151, size: 14)
            label(s.selected == nil ? "Pinch to aim" : "Release to open", y: 130, size: 12)

            if let dx = s.dx, let dy = s.dy {

                // limit the dot to the rim while preserving the direction of the pinch
                let scale = 150 / max(1, hypot(dx, dy) / 0.97)

                // subtract the vertical offset because camera coordinates increase downward
                let dot = NSBezierPath(ovalIn: NSRect(x: 145+scale*dx, y: 145-scale*dy, width: 10, height: 10))
                NSColor.white.setFill()
                dot.fill()
                NSColor.black.setStroke()
                dot.stroke()
            }

        } else if let angle = s.angle {

            NSColor(white: 1, alpha: 0.18).setStroke()
            let track = NSBezierPath(ovalIn: bounds.insetBy(dx: 64, dy: 64))
            track.lineWidth = 6
            track.stroke()

            // map the volume percentage to a clockwise fraction of a full circle
            if let level = s.level, level > 0 {
                let arc = NSBezierPath()
                arc.appendArc(withCenter: center, radius: 86, startAngle: 90,
                              endAngle: 90-3.6*Double(level), clockwise: true)
                arc.lineWidth = 6
                arc.lineCapStyle = .round
                NSColor.systemBlue.setStroke()
                arc.stroke()
            }

            // the white dot follows wrist rotation independently of the blue volume arc
            let a = angle * .pi / 180
            NSColor.white.setFill()
            NSBezierPath(ovalIn: NSRect(x: 145+69*sin(a), y: 145+69*cos(a), width: 10, height: 10)).fill()
            label(s.level.map { "\($0)%" } ?? "--", y: 132, size: 32)
        }
    }
}

final class Desktop: NSObject {

    // create menu bar item
    let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)

    // use a floating panel that can appear without taking focus from the current app
    let panel = NSPanel(contentRect: NSRect(x: 0, y: 0, width: 300, height: 300),
                        styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
    let dial = Dial()
    var tracking = true
    var preview = CommandLine.arguments.contains("--preview")

    func start() {
        // keep the background transparent and pass clicks through to the desktop below
        panel.isOpaque = false
        panel.backgroundColor = .clear
        panel.ignoresMouseEvents = true
        panel.hidesOnDeactivate = false
        panel.level = .floating

        // allow the overlay to follow the user across spaces and fullscreen apps
        panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .ignoresCycle]

        // the dial draws the overlay and receives updates from python
        panel.contentView = dial

        // create menu bar item
        item.button?.image = NSImage(systemSymbolName: "hand.raised.fill", accessibilityDescription: "Hand controls")
        if item.button?.image == nil { item.button?.title = "Hand" }

        let menu = NSMenu()
        menu.autoenablesItems = false

        // each menu tag identifies the command handled by the shared action method
        for (i, title) in ["Enable Tracking", "Show Webcam", "Calibrate…", "Quit Hand Controls"].enumerated() {
            if i == 3 { menu.addItem(.separator()) } // adds a separator before the quit item
            let entry = menu.addItem(withTitle: title, action: #selector(action(_:)), keyEquivalent: "")
            entry.tag = i
            entry.target = self
            if i == 0 || (i == 1 && preview) { entry.state = .on }
        }
        item.menu = menu

        // let python know the menu is ready before it starts tracking
        send("ready")
    }

    func send(_ message: String) {
        print(message)

        // flush each command immediately so python can read it on the next frame
        fflush(stdout)
    }

    @objc func action(_ entry: NSMenuItem) {
        switch entry.tag {
        case 0:
            // pause tracking and calibration together while preserving the preview preference
            tracking.toggle()
            entry.state = tracking ? .on : .off
            item.button?.appearsDisabled = !tracking
            item.menu?.item(withTag: 2)?.isEnabled = tracking
            panel.orderOut(nil)
            send(tracking ? "resume" : "pause")

        case 1:
            // change webcam visibility independently of camera tracking
            // handle in main.py
            preview.toggle()
            entry.state = preview ? .on : .off
            send(preview ? "show" : "hide")

        case 2: send("calibrate")

        default: send("quit")
        }
    }

    func update(_ line: String) {

        // python sends null to hide the panel when no gesture needs an overlay
        guard tracking, let screen = NSScreen.screens.first,
              let hud = try? JSONDecoder().decode(HUD.self, from: Data(line.utf8)) else {
            panel.orderOut(nil)
            return
        }

        let area = screen.visibleFrame

        // map the camera position to the main display and reserve half the panel on each edge
        let x = min(area.maxX-150, max(area.minX+150, area.minX+area.width*hud.x))

        // measure from the top of the display to match the camera axis
        let y = min(area.maxY-150, max(area.minY+150, area.maxY-area.height*hud.y))

        panel.setFrameOrigin(NSPoint(x: x-150, y: y-150))
        dial.state = hud
        dial.needsDisplay = true
        if !panel.isVisible { panel.orderFrontRegardless() }
    }
}

let app = NSApplication.shared

// run as a menu bar helper without a separate dock icon
app.setActivationPolicy(.accessory)
let desktop = Desktop()
desktop.start()

// wait for input off the main thread so the menu stays responsive
DispatchQueue.global().async {
    while let line = readLine() {
        // send all window updates back to the main thread for appkit
        DispatchQueue.main.async { desktop.update(line) }
    }
    
    // exit when python closes the input pipe
    DispatchQueue.main.async { app.terminate(nil) }
}
app.run()
