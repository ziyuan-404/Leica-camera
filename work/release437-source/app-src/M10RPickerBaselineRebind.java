package com.kobbin.leicaflavor;

/** Rebinds selector UI state while keeping the original close/restore target immutable. */
final class M10RPickerBaselineRebind {
    private M10RPickerBaselineRebind() {}

    static boolean allowed(boolean oldActivityUnavailable, boolean oldHasWindowFocus,
            boolean oldPanelStillShowing) {
        return !oldPanelStillShowing && (oldActivityUnavailable || !oldHasWindowFocus);
    }

    static M10RSelectionState selectionForReboundOwner(String initialChoice, String currentChoice) {
        M10RSelectionState state = new M10RSelectionState(initialChoice);
        state.confirmSelection(currentChoice);
        return state;
    }
}
