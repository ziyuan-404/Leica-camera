package com.kobbin.leicaflavor;

/** In-memory selector state; actual mode values are confirmed only by the component readback. */
final class M10RSelectionState {
    static final boolean M10R_ROUTE_READY = true;
    static final class Snapshot {
        private final String selected, latestConfirmedOriginal;
        private final long generation;
        private final boolean routeReady, captureBlocked;
        private Snapshot(String selected,String latest,long generation,boolean routeReady,boolean blocked) {
            this.selected=selected; this.latestConfirmedOriginal=latest; this.generation=generation;
            this.routeReady=routeReady; this.captureBlocked=blocked;
        }
        String selected(){return selected;} String latestConfirmedOriginal(){return latestConfirmedOriginal;}
        long generation(){return generation;} boolean routeReady(){return routeReady;}
        boolean captureBlocked(){return captureBlocked;}
    }
    private final String baselineSelection;
    private String latestConfirmedOriginal, selected;
    private long generation;
    M10RSelectionState(String initial) {
        if (!M3M9StyleTransaction.allowed(initial)) throw new IllegalArgumentException("Expected a known mode-256 selection");
        baselineSelection=initial; selected=initial;
        latestConfirmedOriginal=isOriginal(initial)?initial:"unknown";
    }
    static boolean isOriginal(String value){return "M3".equals(value)||"M9".equals(value);}
    synchronized String selected(){return selected;}
    synchronized String latestConfirmedOriginal(){return latestConfirmedOriginal;}
    synchronized long generation(){return generation;}
    synchronized boolean isM10RSelected(){return "M10R".equals(selected);}
    synchronized boolean captureBlocked(){return isM10RSelected()&&!M10R_ROUTE_READY;}
    synchronized Snapshot snapshot(){return new Snapshot(selected,latestConfirmedOriginal,generation,M10R_ROUTE_READY,captureBlocked());}
    synchronized void selectM10RCandidate(){confirmM10RSelection();}
    synchronized void confirmM10RSelection(){if(!"M10R".equals(selected)){selected="M10R";generation++;}}
    synchronized void confirmOriginalSelection(String value){
        if(!isOriginal(value))throw new IllegalArgumentException("Expected original M3/M9 value");
        if(!value.equals(selected)||!value.equals(latestConfirmedOriginal))generation++;
        selected=value;latestConfirmedOriginal=value;
    }
    synchronized void confirmSelection(String value){
        if("M10R".equals(value)){confirmM10RSelection();return;}
        confirmOriginalSelection(value);
    }
    synchronized String panelClosedPreservingSelection(){return selected;}
    synchronized boolean confirmBaselineRestored(String readback){
        if(!baselineSelection.equals(readback))return false;
        if("M10R".equals(readback))confirmM10RSelection();else confirmOriginalSelection(readback);
        return true;
    }
}
