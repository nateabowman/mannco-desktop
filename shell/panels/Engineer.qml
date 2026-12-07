import QtQuick
import qs.core
import qs.services
Board {
    panelName: "engineer"
    title: Theme.t("ENGINEER / MAINTENANCE", "System monitor")
    StatusView { width: parent.width; message: Sys.stale ? "Telemetry stale or unavailable" : "Live hardware readings / 2 second samples"; failure: Sys.stale }
    Repeater { model: [{key:"cpu",name:"CPU",unit:"%"},{key:"mem",name:"Memory",unit:"%"},{key:"gpu",name:"GPU",unit:"%"},{key:"temperature",name:"Temperature",unit:" °C"},{key:"battery",name:"Battery",unit:"%"}]
        StatusView { required property var modelData; width: parent.width; message: modelData.name + ": " + Sys.reading(modelData.key,modelData.unit) }
    }
    StatusView { width: parent.width; message: "Home filesystem: " + (Sys.stale ? "Stale" : Sys.sample.storage ? Sys.sample.storage.percent + "% used / " + (Sys.sample.storage.total/1073741824).toFixed(1) + " GiB total" : "Unavailable") }
    StatusView { width: parent.width; message: "Network: " + (Sys.stale ? "Stale" : Sys.shownNet || "No connected interface / unavailable") }
    Button { text: "Settings board"; onClicked: Shell.toggle("control") }
}
