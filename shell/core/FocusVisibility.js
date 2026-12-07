.pragma library

function reveal(control) {
    var item = control.parent
    while (item) {
        if (item.contentItem) {
            var p = control.mapToItem(item.contentItem, 0, 0)
            if (item.contentX !== undefined && item.contentWidth > item.width) {
                if (p.x < item.contentX) item.contentX = p.x
                else if (p.x + control.width > item.contentX + item.width) item.contentX = p.x + control.width - item.width
            }
            if (item.contentY !== undefined && item.contentHeight > item.height) {
                if (p.y < item.contentY) item.contentY = p.y
                else if (p.y + control.height > item.contentY + item.height) item.contentY = p.y + control.height - item.height
            }
        }
        item = item.parent
    }
}
