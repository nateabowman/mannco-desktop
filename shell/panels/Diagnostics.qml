import QtQuick
import qs.core
import qs.services
Board {
    id: win
    panelName: "diagnostics"
    title: "Diagnostics and preferences"
    panelWidth: 800
    panelHeight: 680
    onShownChanged: if (shown) Preferences.diagnose()
    StatusView {
        width: parent.width
        message: Preferences.pending ? "Working…" : Preferences.status
        detail: Preferences.path
        failure: Preferences.failure.length > 0 || !Preferences.available
    }
    Flow {
        width: parent.width
        spacing: 8
        Button { text: "Refresh tools"; onClicked: Preferences.diagnose() }
        Button { text: "Retry save"; onClicked: Preferences.retry() }
    }
    Text { text: "Appearance"; color: Theme.textPrimary; font.pixelSize: Theme.bodySize; font.family: Theme.plainFont }
    Button { text: Assets.stealth ? "Work mode: on" : "Work mode: off"; checked: Assets.stealth; onClicked: Assets.stealth = !Assets.stealth }
    Flow {
        width: parent.width
        spacing: 8
        Button { text: "Compact"; checked: Preferences.appearance.density === "compact"; onClicked: Preferences.set("appearance", "density", "compact") }
        Button { text: "Comfortable"; checked: Preferences.appearance.density === "comfortable"; onClicked: Preferences.set("appearance", "density", "comfortable") }
    }
    Text { text: "Text size: " + Math.round(Preferences.appearance.textScale * 100) + "%"; color: Theme.textSecondary; font.pixelSize: Theme.secondarySize; font.family: Theme.plainFont }
    Slider { width: parent.width; accessibleName: "Text scale, 100 to 150 percent"; displayText: Math.round(Theme.textScale*100)+"%"; value: (Preferences.appearance.textScale - 1) * 2; onMoved: v => Preferences.set("appearance", "textScale", Math.round((1 + v / 2) * 20) / 20) }
    Flow {
        width: parent.width
        spacing: 8
        Repeater {
            model: ["full", "reduced", "disabled"]
            Button {
                required property string modelData
                text: "Motion: " + modelData
                checked: Preferences.motion.mode === modelData
                onClicked: Preferences.set("motion", "mode", modelData)
            }
        }
    }
    Text { text: "Import or export preferences"; color: Theme.textPrimary; font.pixelSize: Theme.bodySize; font.family: Theme.plainFont }
    StatusView { width: parent.width; message: "Preferences include no passwords or clipboard contents."; detail: "Import replaces all preference sections. Use a separate absolute filename for export." }
    Field { id: file; width: parent.width; placeholder: "/absolute/path/preferences.json" }
    Flow {
        width: parent.width
        spacing: 8
        Button { text: "Export"; enabled: Preferences.ready && !Preferences.pending; onClicked: Preferences.exportFile(file.text) }
        Button { text: "Import"; destructive: true; enabled: Preferences.ready && !Preferences.pending; onClicked: confirmation.visible = true }
    }
    Row {
        id: confirmation
        visible: false; spacing: 8
        Button { text: "Replace preferences"; destructive: true; onClicked: { Preferences.importFile(file.text); confirmation.visible = false } }
        Button { text: "Cancel"; onClicked: confirmation.visible = false }
    }
    Text { text: "Reset a section"; color: Theme.textPrimary; font.pixelSize: Theme.bodySize; font.family: Theme.plainFont }
    Flow {
        width: parent.width; spacing: 8
        Repeater {
            model: ["appearance","motion","sound","panels","launcher","notifications","idle","monitors"]
            Button { required property string modelData; text: modelData; onClicked: Preferences.reset(modelData) }
        }
    }
    Text { text: "Dependencies"; color: Theme.textPrimary; font.pixelSize: Theme.bodySize; font.family: Theme.plainFont }
    Repeater {
        model: Object.keys(Preferences.tools).sort()
        StatusView {
            required property string modelData
            width: parent.width
            message: modelData + (Preferences.tools[modelData] ? " — available" : " — missing")
            failure: !Preferences.tools[modelData]
        }
    }
    StatusView { width: parent.width; message: "Availability means the executable was found."; detail: "Hardware support, permissions and running services require separate checks. Device controls are available on the settings board." }
}
