package com.kobbin.leicaflavor;

import android.content.Context;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.widget.ImageView;
import com.kobbin.leicaflavor.hkbottomcandidate.resources.R;
import android.content.res.Resources;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

/** Isolated HK-style bottom picker overlay. This class has no mode or preference writer. */
public final class LegendaryBottomControlCandidate {
    public static final boolean GATE_ENABLED = true;
    static final int TYPE_TAG = 0x7f0b0840;
    static final int PICKER_PARENT_ID = 0x7f0b0bbc;
    static final int ORDINARY_PICKER_ID = 0x7f0b0bba;
    static final int LEGENDARY_TYPE = 0xd3;

    private static final Object OWNER_TOKEN = new Object();

    interface CallbackGuard { boolean isCurrent(View parent); }

    enum ReleaseStatus { NOT_OWNED, RELEASED, RELEASED_FROM_FOREIGN_PARENT, UNCERTAIN }

    private static final class Binding {
        final Object owner = OWNER_TOKEN;
        final ViewGroup pickerParent;
        final View ordinaryPicker;
        final ViewGroup overlay;
        final View center;
        final ImageView icon;
        final int overlayId;
        final int centerId;
        final int iconId;
        final int ownerTagKey;
        final CharSequence centerDescription;
        final View.OnClickListener emptyOverlayClick;
        final View.OnClickListener centerClick;
        final View.OnAttachStateChangeListener detachListener;
        final View.OnLayoutChangeListener geometryListener;
        boolean geometryPending;
        int geometryRetries;
        CallbackGuard callbackGuard;
        View.OnClickListener originalPickerClick;
        int forwardedClicks;
        ViewGroup.LayoutParams originalPickerParams;
        final int originalPickerHeight;
        final int originalPickerWidth;
        int appliedPickerHeight;
        int appliedPickerWidth;


        Binding(ViewGroup parent, View ordinary, ViewGroup frame, View centerView,
                ImageView iconView, int frameId, int centerViewId, int iconViewId,
                int tagKey, View.OnClickListener callback, CallbackGuard guard) {
            pickerParent = parent;
            originalPickerParams = parent.getLayoutParams();
            originalPickerHeight = originalPickerParams == null ? 0 : originalPickerParams.height;
            originalPickerWidth = originalPickerParams == null ? 0 : originalPickerParams.width;

            ordinaryPicker = ordinary;
            overlay = frame;
            center = centerView;
            icon = iconView;
            overlayId = frameId;
            centerId = centerViewId;
            iconId = iconViewId;
            ownerTagKey = tagKey;
            centerDescription = centerView.getContentDescription();
            originalPickerClick = callback;
            callbackGuard = guard;
            emptyOverlayClick = view -> { /* consume empty overlay taps */ };
            centerClick = view -> {
                if (isCurrent(this) && isD3Parent(this) && pickerParent.isAttachedToWindow()
                        && pickerParent.isShown() && pickerParent.isEnabled() && overlay.isShown()
                        && originalPickerClick != null && callbackGuard != null) {
                    if (!callbackGuard.isCurrent(pickerParent)) {
                        ReleaseStatus status = releaseOwned(this);
                        if (status == ReleaseStatus.UNCERTAIN)
                            Log.w("LeicaFlavor", "M10R bottom click refused; current owner changed and cleanup is uncertain");
                        return;
                    }
                    // F.b installs this exact callback on the parent. Pass the original parent
                    // view so z4.z.onClick takes its already-existing parent-ID branch to zr().
                    if (pickerParent.performClick()) forwardedClicks++;
                }
            };
            geometryListener = (view, left, top, right, bottom, oldLeft, oldTop, oldRight, oldBottom) -> {
                if (!isCurrent(this) || appliedPickerWidth == 0 || appliedPickerHeight == 0) return;
                if (right - left == appliedPickerWidth && bottom - top == appliedPickerHeight) {
                    geometryRetries = 0; return;
                }
                if (geometryPending || geometryRetries >= 3) return;
                geometryPending = true;
                pickerParent.post(() -> {
                    geometryPending = false;
                    if (!isCurrent(this) || !isD3Parent(this) || callbackGuard == null
                            || !callbackGuard.isCurrent(pickerParent)) return;
                    geometryRetries++;
                    try { applyStockGeometry(this, "native-layout"); }
                    catch (Throwable error) {
                        Log.w("LeicaFlavor", "17U picker late geometry refused", error);
                    }
                });
            };
            detachListener = new View.OnAttachStateChangeListener() {
                @Override public void onViewAttachedToWindow(View view) {}
                @Override public void onViewDetachedFromWindow(View view) {
                    new Handler(Looper.getMainLooper()).post(() -> {
                        if (getOwnedBinding(overlay, ownerTagKey) != Binding.this) return;
                        if (overlay.isAttachedToWindow() && overlay.getParent() == pickerParent) return;
                        ReleaseStatus status = releaseOwned(Binding.this);
                        if (status == ReleaseStatus.UNCERTAIN
                                || status == ReleaseStatus.RELEASED_FROM_FOREIGN_PARENT)
                            Log.w("LeicaFlavor", "M10R bottom detach cleanup reported " + status + "; foreign state preserved");
                    });
                }
            };
        }
    }

    private LegendaryBottomControlCandidate() {}

    /** Production-facing entry. Gate-off returns before reading or changing any view. */
    public static void bind(ViewGroup pickerParent, View ordinaryPicker, ViewGroup overlay,
            View center, ImageView icon, int pickerType, String selectedStyle,
            int expectedOverlayId, int expectedCenterId, int expectedIconId,
            int ownerTagKey, int iconM3, int iconM9, int iconM10r,
            View.OnClickListener originalPickerClick, CallbackGuard callbackGuard) {
        if (!GATE_ENABLED) return;
        bindForReview(pickerParent, ordinaryPicker, overlay, center, icon, pickerType,
                selectedStyle, expectedOverlayId, expectedCenterId, expectedIconId,
                ownerTagKey, iconM3, iconM9, iconM10r, originalPickerClick, callbackGuard, true);
    }

    /**
     * Future 319 F.b after-hook entry. It stays inert until both compile-time and call-site
     * review gates are explicitly changed; the expected callback is F.b's current p5 argument.
     */
    public static boolean inflateAndBind(ViewGroup pickerParent, View ordinaryPicker,
            Context bottomResourceContext, int pickerType, String selectedStyle,
            View.OnClickListener originalPickerClick, CallbackGuard callbackGuard, boolean reviewGate) {
        if (!GATE_ENABLED || !reviewGate) return false;
        return inflateAndBindForBootstrap(pickerParent, ordinaryPicker, bottomResourceContext,
                pickerType, selectedStyle, originalPickerClick, callbackGuard, true);
    }

    /** Main-thread bootstrap seam. The caller owns an independent compile-time gate and fresh tree proof. */
    static boolean inflateAndBindForBootstrap(ViewGroup pickerParent, View ordinaryPicker,
            Context bottomResourceContext, int pickerType, String selectedStyle,
            View.OnClickListener originalPickerClick, CallbackGuard callbackGuard, boolean reviewGate) {
        if (!reviewGate) return false;
        if (pickerParent == null || ordinaryPicker == null) return false;
        if (!hasExactResourceSource(bottomResourceContext)) return false;
        View existing = pickerParent.findViewById(R.id.hk_candidate_legendary_bottom_overlay);
        if (pickerType != LEGENDARY_TYPE) {
            return releaseForParent(pickerParent) != ReleaseStatus.UNCERTAIN;
        }
        if (bottomResourceContext == null || originalPickerClick == null) return false;
        View overlayView = existing;
        boolean createdHere = false;
        if (overlayView == null) {
            LayoutInflater activityInflater = LayoutInflater.from(bottomResourceContext);
            LayoutInflater sidecarInflater = activityInflater.cloneInContext(bottomResourceContext);
            if (sidecarInflater.getContext() != bottomResourceContext) return false;
            overlayView = inflateStockPicker(bottomResourceContext, sidecarInflater, pickerParent);
            if (overlayView == null) return false;
            createdHere = true;
        }
        if (!(overlayView instanceof ViewGroup)) return false;
        View centerView = overlayView.findViewById(R.id.hk_candidate_legendary_center);
        View iconView = overlayView.findViewById(R.id.hk_candidate_legendary_icon);
        if (!(centerView instanceof ViewGroup) || !(iconView instanceof ImageView)) return false;
        if (createdHere)
            return attachAndBindFreshForReview(pickerParent, ordinaryPicker, (ViewGroup)overlayView,
                    centerView, (ImageView)iconView, pickerType, selectedStyle,
                    R.id.hk_candidate_legendary_bottom_overlay,
                    R.id.hk_candidate_legendary_center, R.id.hk_candidate_legendary_icon,
                    R.id.hk_candidate_bottom_owner_tag, R.drawable.hk_candidate_m3_state,
                    R.drawable.hk_candidate_m9_state, R.drawable.hk_candidate_m10r_state,
                    originalPickerClick, callbackGuard, true);
        bindForReview(pickerParent, ordinaryPicker, (ViewGroup)overlayView, centerView,
                (ImageView)iconView, pickerType, selectedStyle,
                R.id.hk_candidate_legendary_bottom_overlay,
                R.id.hk_candidate_legendary_center,
                R.id.hk_candidate_legendary_icon,
                R.id.hk_candidate_bottom_owner_tag,
                R.drawable.hk_candidate_m3_state, R.drawable.hk_candidate_m9_state,
                R.drawable.hk_candidate_m10r_state, originalPickerClick, callbackGuard, true);
        return getOwnedBinding((ViewGroup)overlayView, R.id.hk_candidate_bottom_owner_tag) != null
                && overlayView.getVisibility() == View.VISIBLE;
    }

    /** Inflate the exact stock f3y subtree; only IDs are remapped to private ownership IDs. */
    private static View inflateStockPicker(Context context, LayoutInflater inflater, ViewGroup parent) {
        Resources r = context.getResources();
        if (!"f3y".equals(r.getResourceEntryName(0x7f0e00d3))) return null;
        int selectedEvent = -1;
        try (android.content.res.XmlResourceParser finder = r.getLayout(0x7f0e00d3)) {
            int count = 0;
            for (int event = finder.getEventType(); event != org.xmlpull.v1.XmlPullParser.END_DOCUMENT;
                    event = finder.next(), count++) {
                if (event == org.xmlpull.v1.XmlPullParser.START_TAG
                        && "FrameLayout".equals(finder.getName())
                        && finder.getAttributeResourceValue("http://schemas.android.com/apk/res/android",
                            "id", 0) == 0x7f0b0c33) { selectedEvent = count; break; }
            }
        } catch (Exception error) { return null; }
        if (selectedEvent < 1) return null;
        try (android.content.res.XmlResourceParser parser = r.getLayout(0x7f0e00d3)) {
                // LayoutInflater advances with next() before looking for the root START_TAG.
                // Hand it the event immediately BEFORE the selected subtree, not its START_TAG.
                for (int event = 0; event < selectedEvent - 1; event++) parser.next();
                if (parser.getEventType() == org.xmlpull.v1.XmlPullParser.START_TAG) return null;
                View view = inflater.inflate(parser, parent, false);
                View center = view.findViewById(0x7f0b0c31);
                View icon = view.findViewById(0x7f0b0c32);
                if (view.getId() != 0x7f0b0c33 || !(view instanceof android.widget.FrameLayout)
                        || !(center instanceof android.widget.LinearLayout)
                        || !(icon instanceof ImageView) || center.getParent() != view
                        || icon.getParent() != center) return null;
                view.setId(R.id.hk_candidate_legendary_bottom_overlay);
                center.setId(R.id.hk_candidate_legendary_center);
                icon.setId(R.id.hk_candidate_legendary_icon);
                view.setVisibility(View.GONE);
                return view;
        } catch (Exception error) {
            Log.w("LeicaFlavor", "Pinned 17U picker subtree could not be inflated", error);
        }
        return null;
    }

    /** Remove only the private, newly inflated view if binding failed before ownership was claimed. */
    private static void removeFreshOverlay(ViewGroup pickerParent, View overlayView) {
        if (pickerParent != null && overlayView != null
                && overlayView.getId() == R.id.hk_candidate_legendary_bottom_overlay
                && overlayView.getParent() == pickerParent
                && overlayView.getTag(R.id.hk_candidate_bottom_owner_tag) == null) {
            try { pickerParent.removeView(overlayView); }
            catch (Throwable ignored) { Log.w("LeicaFlavor", "Unclaimed bottom overlay rollback failed"); }
        }
    }

    /** Test seam and fresh-inflate path: attach only this private view, then roll it back on failure. */
    static boolean attachAndBindFreshForReview(ViewGroup pickerParent, View ordinaryPicker,
            ViewGroup overlay, View center, ImageView icon, int pickerType, String selectedStyle,
            int expectedOverlayId, int expectedCenterId, int expectedIconId, int ownerTagKey,
            int iconM3, int iconM9, int iconM10r, View.OnClickListener originalPickerClick,
            CallbackGuard callbackGuard, boolean gate) {
        if (!gate || pickerParent == null || overlay == null || overlay.getParent() != null
                || overlay.getId() != R.id.hk_candidate_legendary_bottom_overlay
                || overlay.getVisibility() != View.GONE
                || overlay.getTag(R.id.hk_candidate_bottom_owner_tag) != null) return false;
        try {
            pickerParent.addView(overlay);
            if (overlay.getParent() != pickerParent) {
                removeFreshOverlay(pickerParent, overlay);
                return false;
            }
            bindForReview(pickerParent, ordinaryPicker, overlay, center, icon, pickerType,
                    selectedStyle, expectedOverlayId, expectedCenterId, expectedIconId,
                    ownerTagKey, iconM3, iconM9, iconM10r, originalPickerClick,
                    callbackGuard, true);
            if (getOwnedBinding(overlay, ownerTagKey) == null) {
                removeFreshOverlay(pickerParent, overlay);
                return false;
            }
            return overlay.getVisibility() == View.VISIBLE;
        } catch (Throwable ignored) {
            removeFreshOverlay(pickerParent, overlay);
            return false;
        }
    }

    /** Test seam. A future integration must pass F.b's current p5 callback and generated IDs. */
    static void bindForReview(ViewGroup pickerParent, View ordinaryPicker, ViewGroup overlay,
            View center, ImageView icon, int pickerType, String selectedStyle,
            int expectedOverlayId, int expectedCenterId, int expectedIconId,
            int ownerTagKey, int iconM3, int iconM9, int iconM10r,
            View.OnClickListener originalPickerClick, CallbackGuard callbackGuard, boolean gate) {
        if (!gate) return;
        Binding owned = getOwnedBinding(overlay, ownerTagKey);
        if (pickerType != LEGENDARY_TYPE) {
            releaseOwned(owned);
            return;
        }

        int stateIcon = iconFor(selectedStyle, iconM3, iconM9, iconM10r);
        if (stateIcon == 0 || originalPickerClick == null
                || !validPickerOwner(pickerParent, ordinaryPicker, overlay, center, icon,
                    expectedOverlayId, expectedCenterId, expectedIconId, ownerTagKey)
                || !isD3Parent(pickerParent)) {
            releaseOwned(owned);
            return;
        }
        int stockIcon = stockStateIconFor(selectedStyle, isChineseLocale(icon.getContext()));
        if (stockIcon == 0) {
            releaseOwned(owned);
            return;
        }

        if (owned == null) {
            // The included candidate layout starts GONE and has no owner tag. Refuse to claim
            // a visible view or a tag already owned by another component.
            if (overlay.getVisibility() != View.GONE || overlay.getTag(ownerTagKey) != null
                    || pickerParent.getTag(ownerTagKey) != null)
                return;
            owned = new Binding(pickerParent, ordinaryPicker, overlay, center, icon,
                    expectedOverlayId, expectedCenterId, expectedIconId,
                    ownerTagKey, originalPickerClick, callbackGuard);
            try {
                pickerParent.setTag(ownerTagKey, owned);
                overlay.setTag(ownerTagKey, owned);
                overlay.addOnAttachStateChangeListener(owned.detachListener);
                pickerParent.addOnLayoutChangeListener(owned.geometryListener);
            } catch (Throwable ignored) {
                if (pickerParent.getTag(ownerTagKey) == owned) pickerParent.setTag(ownerTagKey, null);
                if (overlay.getTag(ownerTagKey) == owned) overlay.setTag(ownerTagKey, null);
                return;
            }
        } else if (!sameBinding(owned, pickerParent, ordinaryPicker, overlay, center, icon,
                    expectedOverlayId, expectedCenterId, expectedIconId, ownerTagKey)) {
            return;
        }

        owned.originalPickerClick = originalPickerClick;
        owned.callbackGuard = callbackGuard;
        try {
            // The ordinary picker is observed only for identity/parent checks. This candidate
            // never changes its visibility, alpha, click handling, or accessibility state.
            icon.setImageResource(stockIcon);
            // Preserve source f3y ImageView's CENTER_CROP, including the original logo/model sizing.
            icon.setScaleType(ImageView.ScaleType.CENTER_CROP);
            overlay.setBackgroundResource(0x7f080fe9);
            center.setBackgroundResource(0x7f08075a);
            icon.setContentDescription(description(selectedStyle));
            center.setContentDescription(description(selectedStyle));
            center.setOnClickListener(owned.centerClick);
            overlay.setOnClickListener(owned.emptyOverlayClick);
            applyStockGeometry(owned, "bind");
            overlay.setVisibility(View.VISIBLE);
        } catch (Throwable ignored) {
            releaseOwned(owned);
        }
    }

    private static void applyStockGeometry(Binding binding, String source) {
        if (!isCurrent(binding) || !isD3Parent(binding) || binding.callbackGuard == null
                || !binding.callbackGuard.isCurrent(binding.pickerParent))
            throw new IllegalStateException("Stock picker geometry owner changed");
            int height = Math.max(binding.overlay.getBackground().getIntrinsicHeight(),
                    binding.center.getBackground().getIntrinsicHeight());
            int width = Math.max(binding.overlay.getBackground().getIntrinsicWidth(),
                    binding.center.getBackground().getIntrinsicWidth());
            ViewGroup.LayoutParams params = binding.pickerParent.getLayoutParams();
            if (width <= 0 || height <= 0 || params == null || binding.originalPickerParams == null)
                throw new IllegalStateException("Stock picker parent geometry is unavailable");
            if (params != binding.originalPickerParams) {
                // The OEM bottom-action layout replaces its params after the picker bind.
                // Accept only the exact original native size and LayoutParams class, while
                // the exact current M256/D3 owner and its callback remain verified above.
                if (params.getClass() != binding.originalPickerParams.getClass()
                        || params.width != binding.originalPickerWidth
                        || params.height != binding.originalPickerHeight)
                    throw new IllegalStateException("Unrecognized replacement picker geometry");
                binding.originalPickerParams = params;
                Log.i("LeicaFlavor", "17U_PICKER_GEOMETRY adopted-native-baseline-params");
            }
            if (binding.appliedPickerHeight != 0 && params.height != binding.appliedPickerHeight
                    && params.height != binding.originalPickerHeight)
                throw new IllegalStateException("Stock picker parent geometry changed externally");
            if (binding.appliedPickerWidth != 0 && params.width != binding.appliedPickerWidth
                    && params.width != binding.originalPickerWidth)
                throw new IllegalStateException("Stock picker parent width changed externally");
            params.width = width;
            params.height = height;
            binding.appliedPickerWidth = width;
            binding.appliedPickerHeight = height;
            binding.pickerParent.setLayoutParams(params);
        Log.i("LeicaFlavor", "17U_PICKER_GEOMETRY source=" + source + " target="
                + width + "x" + height + " measured=" + binding.pickerParent.getWidth()
                + "x" + binding.pickerParent.getHeight());
    }

    /** Releases only a Binding installed by this class on this exact candidate overlay. */
    static ReleaseStatus releaseForReview(ViewGroup overlay, int ownerTagKey, boolean gate) {
        if (!gate) return ReleaseStatus.NOT_OWNED;
        return releaseOwned(getOwnedBinding(overlay, ownerTagKey));
    }

    static boolean ownsOverlayForBootstrap(ViewGroup parent, ViewGroup overlay, int ownerTagKey) {
        Binding binding = getOwnedBinding(overlay, ownerTagKey);
        return binding != null && binding.pickerParent == parent && isCurrent(binding);
    }

    static int forwardedClicksForBootstrap(ViewGroup parent, int ownerTagKey) {
        Object value = parent == null ? null : parent.getTag(ownerTagKey);
        return value instanceof Binding && ((Binding)value).owner == OWNER_TOKEN
                && ((Binding)value).pickerParent == parent ? ((Binding)value).forwardedClicks : 0;
    }

    /** Binder/lifecycle release for the exact 319 picker parent; never removes foreign views. */
    static ReleaseStatus releaseForParent(ViewGroup pickerParent) {
        if (pickerParent == null) return ReleaseStatus.NOT_OWNED;
        int ownerTagKey = R.id.hk_candidate_bottom_owner_tag;
        Object tag = pickerParent.getTag(ownerTagKey);
        if (pickerParent.getId() != PICKER_PARENT_ID)
            return tag == null ? ReleaseStatus.NOT_OWNED : ReleaseStatus.UNCERTAIN;
        if (tag instanceof Binding && ((Binding)tag).pickerParent == pickerParent)
            return releaseOwned((Binding)tag);
        View value = pickerParent.findViewById(R.id.hk_candidate_legendary_bottom_overlay);
        Binding binding = value instanceof ViewGroup ? getOwnedBinding((ViewGroup)value, ownerTagKey) : null;
        if (binding != null) return releaseOwned(binding);
        return tag == null ? ReleaseStatus.NOT_OWNED : ReleaseStatus.UNCERTAIN;
    }

    static int iconFor(String selectedStyle, int iconM3, int iconM9, int iconM10r) {
        // Android resource IDs are signed Java ints; accept this package's generated IDs only.
        if (iconM3 != R.drawable.hk_candidate_m3_state
                || iconM9 != R.drawable.hk_candidate_m9_state
                || iconM10r != R.drawable.hk_candidate_m10r_state
                || iconM3 == iconM9 || iconM3 == iconM10r || iconM9 == iconM10r) return 0;
        if ("M3".equals(selectedStyle)) return iconM3;
        if ("M9".equals(selectedStyle)) return iconM9;
        if ("M10R".equals(selectedStyle)) return iconM10r;
        return 0;
    }

    static int stockStateIconFor(String selectedStyle, boolean chineseLocale) {
        if ("M3".equals(selectedStyle)) return 0x7f080b28;
        if ("M9".equals(selectedStyle)) return 0x7f080b2d;
        if ("M10R".equals(selectedStyle)) return 0x7f080b23;
        return 0;
    }

    private static boolean isChineseLocale(Context context) {
        if (context == null) return false;
        java.util.Locale locale = context.getResources().getConfiguration().locale;
        return locale != null && "zh".equals(locale.getLanguage());
    }

    private static boolean validPickerOwner(ViewGroup pickerParent, View ordinaryPicker,
            ViewGroup overlay, View center, ImageView icon, int expectedOverlayId,
            int expectedCenterId, int expectedIconId, int ownerTagKey) {
        return pickerParent != null && ordinaryPicker != null && overlay != null
                && center != null && icon != null
                && pickerParent.getId() == PICKER_PARENT_ID
                && ordinaryPicker.getId() == ORDINARY_PICKER_ID
                && ordinaryPicker.getParent() == pickerParent
                && overlay.getParent() == pickerParent
                && center.getParent() == overlay
                && icon.getParent() == center
                && expectedOverlayId != 0 && expectedCenterId != 0 && expectedIconId != 0
                && expectedOverlayId == R.id.hk_candidate_legendary_bottom_overlay
                && expectedCenterId == R.id.hk_candidate_legendary_center
                && expectedIconId == R.id.hk_candidate_legendary_icon
                && expectedOverlayId != expectedCenterId && expectedOverlayId != expectedIconId
                && expectedCenterId != expectedIconId
                && expectedOverlayId != PICKER_PARENT_ID && expectedOverlayId != ORDINARY_PICKER_ID
                && expectedCenterId != PICKER_PARENT_ID && expectedCenterId != ORDINARY_PICKER_ID
                && expectedIconId != PICKER_PARENT_ID && expectedIconId != ORDINARY_PICKER_ID
                && overlay.getId() == expectedOverlayId
                && center.getId() == expectedCenterId
                && icon.getId() == expectedIconId
                && ownerTagKey == R.id.hk_candidate_bottom_owner_tag && ownerTagKey != TYPE_TAG
                && ownerTagKey != expectedOverlayId && ownerTagKey != expectedCenterId
                && ownerTagKey != expectedIconId
                && ownerTagKey != PICKER_PARENT_ID && ownerTagKey != ORDINARY_PICKER_ID
                && pickerParent.isAttachedToWindow() && pickerParent.isShown()
                && center.isClickable();
    }

    private static boolean hasExactResourceSource(Context context) {
        if (context == null) return false;
        try {
            Resources resources = context.getResources();
            String pkg = "com.kobbin.leicaflavor.hkbottomcandidate.resources";
            return exactResource(resources, R.layout.hk_legendary_bottom_overlay_candidate,
                        pkg, "layout", "hk_legendary_bottom_overlay_candidate")
                    && exactResource(resources, R.id.hk_candidate_bottom_owner_tag,
                        pkg, "id", "hk_candidate_bottom_owner_tag")
                    && exactResource(resources, R.id.hk_candidate_legendary_bottom_overlay,
                        pkg, "id", "hk_candidate_legendary_bottom_overlay")
                    && exactResource(resources, R.id.hk_candidate_legendary_center,
                        pkg, "id", "hk_candidate_legendary_center")
                    && exactResource(resources, R.id.hk_candidate_legendary_icon,
                        pkg, "id", "hk_candidate_legendary_icon")
                    && exactResource(resources, R.drawable.hk_candidate_m3_state,
                        pkg, "drawable", "hk_candidate_m3_state")
                    && exactResource(resources, R.drawable.hk_candidate_m9_state,
                        pkg, "drawable", "hk_candidate_m9_state")
                    && exactResource(resources, R.drawable.hk_candidate_m10r_state,
                        pkg, "drawable", "hk_candidate_m10r_state");
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static boolean exactResource(Resources resources, int id, String packageName,
            String typeName, String entryName) {
        if (resources == null || id == 0 || (id >>> 24) != 0x80) return false;
        try {
            Class<?> type = resources.getClass();
            String actualPackage = (String)type.getMethod("getResourcePackageName", int.class).invoke(resources, id);
            String actualType = (String)type.getMethod("getResourceTypeName", int.class).invoke(resources, id);
            String actualEntry = (String)type.getMethod("getResourceEntryName", int.class).invoke(resources, id);
            return packageName.equals(actualPackage) && typeName.equals(actualType) && entryName.equals(actualEntry);
        } catch (Throwable unavailable) { return false; }
    }

    private static boolean isD3Parent(Binding binding) {
        return isD3Parent(binding.pickerParent);
    }

    private static boolean isD3Parent(ViewGroup pickerParent) {
        return pickerParent != null
                && Integer.valueOf(LEGENDARY_TYPE).equals(pickerParent.getTag(TYPE_TAG));
    }

    private static boolean isCurrent(Binding binding) {
        return binding != null && binding.owner == OWNER_TOKEN
                && binding.overlay.getTag(binding.ownerTagKey) == binding
                && binding.pickerParent.getTag(binding.ownerTagKey) == binding
                && binding.overlay.getId() == binding.overlayId
                && binding.center.getId() == binding.centerId
                && binding.icon.getId() == binding.iconId
                && binding.overlay.getParent() == binding.pickerParent
                && binding.center.getParent() == binding.overlay
                && binding.icon.getParent() == binding.center
                && binding.ordinaryPicker.getParent() == binding.pickerParent
                && binding.pickerParent.getId() == PICKER_PARENT_ID
                && binding.ordinaryPicker.getId() == ORDINARY_PICKER_ID;
    }

    private static boolean sameBinding(Binding binding, ViewGroup parent, View ordinary,
            ViewGroup overlay, View center, ImageView icon, int overlayId, int centerId,
            int iconId, int ownerTagKey) {
        return binding != null && binding.owner == OWNER_TOKEN
                && binding.pickerParent == parent && binding.ordinaryPicker == ordinary
                && binding.overlay == overlay && binding.center == center && binding.icon == icon
                && binding.overlayId == overlayId && binding.centerId == centerId
                && binding.iconId == iconId && binding.ownerTagKey == ownerTagKey
                && overlay.getTag(ownerTagKey) == binding && parent.getTag(ownerTagKey) == binding
                && isCurrent(binding);
    }

    private static Binding getOwnedBinding(ViewGroup overlay, int ownerTagKey) {
        if (overlay == null || ownerTagKey == 0) return null;
        Object tag = overlay.getTag(ownerTagKey);
        if (!(tag instanceof Binding)) return null;
        Binding binding = (Binding)tag;
        return binding.owner == OWNER_TOKEN && binding.overlay == overlay
                && binding.pickerParent.getTag(ownerTagKey) == binding ? binding : null;
    }

    private static ReleaseStatus releaseOwned(Binding binding) {
        if (binding == null) return ReleaseStatus.NOT_OWNED;
        ViewGroup overlay = binding.overlay;
        ViewGroup parent = binding.pickerParent;
        int ownerTagKey = binding.ownerTagKey;
        if (binding.owner != OWNER_TOKEN || overlay.getTag(ownerTagKey) != binding
                || parent.getTag(ownerTagKey) != binding || parent.getId() != PICKER_PARENT_ID
                || binding.ordinaryPicker.getId() != ORDINARY_PICKER_ID
                || binding.ordinaryPicker.getParent() != parent
                || overlay.getId() != binding.overlayId || binding.center.getId() != binding.centerId
                || binding.icon.getId() != binding.iconId
                || binding.center.getParent() != overlay || binding.icon.getParent() != binding.center)
            return ReleaseStatus.UNCERTAIN;
        ViewParent actualParent = overlay.getParent();
        boolean foreignParent = actualParent != null && actualParent != parent;
        if (foreignParent && !(actualParent instanceof ViewGroup)) return ReleaseStatus.UNCERTAIN;
        try {
            overlay.removeOnAttachStateChangeListener(binding.detachListener);
            parent.removeOnLayoutChangeListener(binding.geometryListener);
            if (overlay.getVisibility() == View.VISIBLE) overlay.setVisibility(View.GONE);
            binding.center.setOnClickListener(null);
            overlay.setOnClickListener(null);
            binding.center.setContentDescription(binding.centerDescription);
            if (overlay.getParent() == parent) parent.removeView(overlay);
            else if (overlay.getParent() instanceof ViewGroup)
                ((ViewGroup)overlay.getParent()).removeView(overlay);
            if (overlay.getParent() != null) return ReleaseStatus.UNCERTAIN;
            if (overlay.getTag(ownerTagKey) == binding) overlay.setTag(ownerTagKey, null);
            ViewGroup.LayoutParams params = parent.getLayoutParams();
            if (binding.appliedPickerWidth != 0 && params == binding.originalPickerParams
                    && params.width == binding.appliedPickerWidth) {
                params.width = binding.originalPickerWidth;
                parent.setLayoutParams(params);
            }
            if (binding.appliedPickerHeight != 0 && params == binding.originalPickerParams
                    && params.height == binding.appliedPickerHeight) {
                params.height = binding.originalPickerHeight;
                parent.setLayoutParams(params);
            }
            if (parent.getTag(ownerTagKey) == binding) parent.setTag(ownerTagKey, null);
            return foreignParent ? ReleaseStatus.RELEASED_FROM_FOREIGN_PARENT : ReleaseStatus.RELEASED;
        } catch (Throwable ignored) {
            Log.w("LeicaFlavor", "M10R bottom overlay release failed; ownership retained");
            return ReleaseStatus.UNCERTAIN;
        }
    }

    private static String description(String selectedStyle) {
        return "当前风格：" + selectedStyle + "。点击沿用现有选择入口。";
    }
}
