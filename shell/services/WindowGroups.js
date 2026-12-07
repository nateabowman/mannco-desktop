.pragma library
function group(windows, pins, monitor) {
    var groups = [], byId = {}
    function ensure(id) { if (!byId[id]) { byId[id] = {id:id,windows:[],pinned:false,active:false,minimized:false,attention:false}; groups.push(byId[id]) }; return byId[id] }
    for (var pin of pins) ensure(pin.toLowerCase()).pinned = true
    for (var window of windows) {
        if (monitor !== null && window.monitor !== monitor) continue
        var entry = ensure(window.cls.toLowerCase())
        entry.windows.push(window); entry.active = entry.active || window.active
        entry.attention = entry.attention || !!window.attention
    }
    for (var entry of groups) entry.minimized = entry.windows.length>0 && entry.windows.every(w => w.minimized)
    return groups
}
