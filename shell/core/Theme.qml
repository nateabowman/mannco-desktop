pragma Singleton
import Quickshell
import QtQuick
import qs.services
Singleton {
    readonly property bool stealth: Assets.stealth
    function t(themed, plain) { return stealth ? plain : themed }
    readonly property color accent: (Quickshell.env("MANNCO_GREETER") === "1" ? "neutral" : Team.team) === "RED" ? "#A34E43" : (Quickshell.env("MANNCO_GREETER") === "1" ? "neutral" : Team.team) === "BLU" ? "#537D88" : "#A8894F"
    readonly property color teal: stealth ? "#B7B4AA" : (Quickshell.env("MANNCO_GREETER") === "1" ? "neutral" : Team.team) === "RED" ? "#E59786" : (Quickshell.env("MANNCO_GREETER") === "1" ? "neutral" : Team.team) === "BLU" ? "#A8CBD5" : "#BDA378"
    readonly property color selectionFill: (Quickshell.env("MANNCO_GREETER") === "1" ? "neutral" : Team.team) === "RED" ? "#753B35" : (Quickshell.env("MANNCO_GREETER") === "1" ? "neutral" : Team.team) === "BLU" ? "#354F57" : "#574B38"
    readonly property color tealDim: "#827969"
    readonly property color white: "#F1E6CE"
    readonly property color text: "#F1E6CE"
    readonly property color muted: "#C7BFAE"
    readonly property color faint: "#C7BFAE"
    readonly property color steel: "#3B3935"
    readonly property color base: "#242321"
    readonly property color amber: "#E5C078"
    readonly property color red: "#E59786"
    readonly property color panel: base
    readonly property color panelSolid: base
    readonly property color line: "#777064"
    readonly property color fill: "#3B3935"
    FontLoader { id: heading; source: Assets.role("heading","../assets/fonts/DejaVuSansCondensed-Bold.ttf") }
    FontLoader { id: secondary; source: Assets.role("secondary","../assets/fonts/DejaVuSansCondensed-Bold.ttf") }
    FontLoader { id: numbers; source: Assets.role("numerals","../assets/fonts/DejaVuSansMono.ttf") }
    FontLoader { id: body; source: "../assets/fonts/DejaVuSans.ttf" }
    FontLoader { id: fixed; source: "../assets/fonts/DejaVuSansMono.ttf" }
    readonly property string plainFont: body.name
    readonly property string label: stealth || heading.status !== FontLoader.Ready ? body.name : heading.name
    readonly property string secondaryFont: secondary.status === FontLoader.Ready ? secondary.name : body.name
    readonly property string numeralFont: numbers.status === FontLoader.Ready ? numbers.name : fixed.name
    readonly property string glyphs: ""
    readonly property string mono: fixed.name
    readonly property string icons: body.name
    readonly property real spacing: stealth ? 0 : 0.8
    readonly property int barHeight: Math.round(46 * textScale)
    readonly property int cut: 0
    readonly property color surface: panelSolid
    readonly property color surfaceRaised: steel
    readonly property color border: "#777064"
    readonly property color textPrimary: white
    readonly property color textSecondary: muted
    readonly property color interaction: white
    readonly property color interactionFill: fill
    readonly property color warning: amber
    readonly property color error: red
    readonly property color focusRing: "#F6D788"
    readonly property int unit: 4
    readonly property real textScale: Preferences.appearance.textScale
    readonly property int bodySize: Math.round(14 * textScale)
    readonly property int secondarySize: Math.round(12 * textScale)
    readonly property int controlHeight: Math.round((Preferences.appearance.density === "compact" ? 32 : 36) * textScale)
    readonly property int feedbackDuration: Preferences.motion.mode === "disabled" ? 0 : 100
    readonly property int surfaceDuration: Preferences.motion.mode === "disabled" ? 0 : Preferences.motion.mode === "reduced" ? 60 : 160
    readonly property bool fullMotion: Preferences.motion.mode === "full"
    readonly property bool ambientMotion: false
}
