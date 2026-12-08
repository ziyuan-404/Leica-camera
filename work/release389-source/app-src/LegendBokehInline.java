package com.kobbin.leicaflavor;

import android.app.Activity;
import android.content.Context;
import android.content.ContextWrapper;
import android.content.res.Resources;
import android.graphics.Color;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.style.RelativeSizeSpan;
import android.util.AttributeSet;
import android.view.Gravity;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import com.android.camera.legendbokehui.LegendBokehResources;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Inline camera controls from the original 18P XML/artwork and OEM slider. */
final class LegendBokehInline {
    private static final int LENS_CARD=0x7f0e00f7, NONE_CARD=0x7f0e0274;
    private static final int LENS_35=0x7f0805de, LENS_75=0x7f0805e0, OFF=0x7f080590;
    private static final Handler MAIN=new Handler(Looper.getMainLooper());
    static final class Option {
        final String label; final float focal, defaultAperture; final float[] apertures;
        Option(String label,float focal,float[] values,float defaultAperture) {
            this.label=label;this.focal=focal;this.apertures=values.clone();this.defaultAperture=defaultAperture;
        }
    }
    interface Listener { void onChange(int index,boolean enabled,float aperture); }
    static View makeButton(Activity activity) {
        LinearLayout row=new LinearLayout(activity) {
            View ev;float previousY;android.view.ViewTreeObserver.OnPreDrawListener avoidOverlap;
            @Override protected void onAttachedToWindow(){super.onAttachedToWindow();
                avoidOverlap=()->{View tip=findCamera(activity,"tip_base_layout");
                    View current=findCamera(activity,"panel_entrance_root");
                    if(!(current instanceof ViewGroup)||tip==null||((ViewGroup)current).findViewById(tip.getId())!=tip)current=null;
                    if(current!=ev){restoreEv();ev=current;if(ev!=null)previousY=ev.getTranslationY();}
                    if(ev!=null&&"打开ev面板".contentEquals(tip.getContentDescription()==null?"":tip.getContentDescription()))
                        ev.setTranslationY(previousY-Math.min(dp(activity,52),Math.max(0,ev.getTop())));
                    else if(ev!=null)ev.setTranslationY(previousY);return true;};
                getViewTreeObserver().addOnPreDrawListener(avoidOverlap);
            }
            void restoreEv(){if(ev!=null){ev.setTranslationY(previousY);ev=null;}}
            @Override protected void onDetachedFromWindow(){
                if(avoidOverlap!=null&&getViewTreeObserver().isAlive())getViewTreeObserver().removeOnPreDrawListener(avoidOverlap);
                restoreEv();super.onDetachedFromWindow();
            }
        };row.setGravity(Gravity.CENTER_VERTICAL);
        ImageView icon=new ImageView(activity);icon.setScaleType(ImageView.ScaleType.FIT_CENTER);
        row.addView(icon,new LinearLayout.LayoutParams(dp(activity,24),dp(activity,24)));
        TextView focal=new TextView(activity);focal.setTextSize(10);focal.setIncludeFontPadding(false);
        row.addView(focal,new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT,ViewGroup.LayoutParams.WRAP_CONTENT));
        row.setMinimumHeight(dp(activity,48));row.setMinimumWidth(dp(activity,48));
        return row;
    }
    static void buttonState(View button,LegendBokehResources.Icons icons,boolean enabled,float focal) {
        LinearLayout row=(LinearLayout)button;ImageView image=(ImageView)row.getChildAt(0);TextView text=(TextView)row.getChildAt(1);
        if(icons!=null){Drawable drawable=(enabled?icons.on():icons.off()).getConstantState().newDrawable().mutate();
            drawable.setTint(enabled?icons.resources().getColor(0x7f060388,null):Color.WHITE);image.setImageDrawable(drawable);}
        text.setText(enabled?number(focal)+"\nmm":"");text.setTextColor(0xffffce16);
        button.setContentDescription(enabled?"虚化已开启，"+number(focal)+"mm":"虚化已关闭");
    }
    static void placeButton(Activity activity,View button) {
        FrameLayout content=activity.findViewById(android.R.id.content);View preview=findCamera(activity,"preview_surface_view");
        if(content==null||preview==null||preview.getHeight()==0)return;
        int[] p=new int[2],c=new int[2];preview.getLocationInWindow(p);content.getLocationInWindow(c);
        FrameLayout.LayoutParams lp=new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT,dp(activity,48),Gravity.TOP|Gravity.LEFT);
        lp.leftMargin=dp(activity,16);lp.topMargin=p[1]-c[1]+preview.getHeight()-dp(activity,56);
        button.setLayoutParams(lp);
    }
    static Panel show(Activity activity,LegendBokehResources.Icons icons,List<Option> options,int selected,
            boolean enabled,float aperture,View button,Listener listener,Runnable dismissed)throws Exception {
        return new Panel(activity,icons,options,selected,enabled,aperture,button,listener,dismissed);
    }
    static final class Panel {
        final Activity activity;final FrameLayout content;final LinearLayout root;final Resources source;
        final List<Option> options;final Listener listener;final Runnable dismissed;final View button;
        final HorizontalScrollView scroll;final ArrayList<OriginalLayout> cards=new ArrayList<>();
        final ArrayList<View> hidden=new ArrayList<>();final ArrayList<Integer> previousVisibility=new ArrayList<>();
        final LegendBokehOemSlider slider;final TextView apertureText;final Runnable send;View outside;
        android.view.ViewTreeObserver.OnPreDrawListener maintainHidden;
        boolean enabled,closed,updating;int selected;float aperture;
        Panel(Activity a,LegendBokehResources.Icons icons,List<Option> options,int index,boolean enabled,
                float aperture,View button,Listener listener,Runnable dismissed)throws Exception {
            if(options.isEmpty()||index<0||index>=options.size())throw new IllegalArgumentException("No exact focal option");
            this.activity=a;this.source=icons.resources();this.options=options;this.listener=listener;
            this.dismissed=dismissed;this.button=button;this.selected=index;this.enabled=enabled;this.aperture=aperture;
            content=a.findViewById(android.R.id.content);if(content==null)throw new IllegalStateException("Camera content absent");
            Context context=sourceContext(a,source);root=new LinearLayout(a);root.setOrientation(LinearLayout.VERTICAL);
            root.setClickable(true);root.setTag("leica-original-bokeh-inline");
            TextView title=new TextView(a);title.setText(source.getString(0x7f1405e3));title.setTextColor(Color.WHITE);
            title.setTextSize(14);title.setGravity(Gravity.CENTER);root.addView(title,new LinearLayout.LayoutParams(-1,dp(a,24)));
            scroll=new HorizontalScrollView(a);scroll.setHorizontalScrollBarEnabled(false);scroll.setFillViewport(true);
            scroll.setFadingEdgeLength(dp(a,18));scroll.setHorizontalFadingEdgeEnabled(true);
            LinearLayout row=new LinearLayout(context);row.setGravity(Gravity.CENTER_VERTICAL|Gravity.CENTER_HORIZONTAL);
            row.setPadding(dp(a,16),0,dp(a,16),0);scroll.addView(row,new HorizontalScrollView.LayoutParams(-2,-1));
            root.addView(scroll,new LinearLayout.LayoutParams(-1,dimension(source,"dwi")));
            LayoutInflater inflater=originalInflater(context);
            OriginalLayout none=inflate(inflater,source,NONE_CARD,row);bindCard(none,source,OFF,"","无",!enabled,a);
            none.view.setContentDescription("无");none.get(source,"name_text_view").setVisibility(View.GONE);
            cards.add(none);row.addView(none.view);none.view.setOnClickListener(v->{this.enabled=false;flush();close();});
            for(int i=0;i<options.size();i++){
                final int optionIndex=i;Option option=options.get(i);OriginalLayout card=inflate(inflater,source,LENS_CARD,row);
                bindCard(card,source,option.focal>=70?LENS_75:LENS_35,number(option.focal)+"\nmm","",enabled&&i==index,a);
                card.view.setContentDescription(option.label);cards.add(card);row.addView(card.view);
                card.view.setOnClickListener(v->{this.selected=optionIndex;this.enabled=true;this.aperture=option.defaultAperture;sync(this.enabled,this.selected,this.aperture);flush();});
            }
            FrameLayout ruler=new FrameLayout(a);ruler.setBackgroundColor(Color.BLACK);
            apertureText=new TextView(a);apertureText.setTextColor(Color.WHITE);apertureText.setTextSize(14);
            apertureText.setGravity(Gravity.CENTER);apertureText.setIncludeFontPadding(false);
            send=()->{if(!closed&&!updating)listener.onChange(this.selected,this.enabled,this.aperture);};
            int tickCount=(options.get(index).apertures.length-1)*3+1;
            int spacing=dimension(source,tickCount<20?"e38":tickCount<40?"e39":"e3_");
            slider=new LegendBokehOemSlider(a,spacing,source.getColor(0x7f060388,null),(value,finished)->{
                if(closed||updating||!this.enabled)return;float[] values=this.options.get(this.selected).apertures;
                if(value<0||value>=values.length)return;this.aperture=values[value];apertureText.setText("f"+number(this.aperture));
                MAIN.removeCallbacks(send);if(finished)send.run();else MAIN.postDelayed(send,180);
            });
            FrameLayout.LayoutParams sliderParams=new FrameLayout.LayoutParams(-1,dp(a,25),Gravity.TOP);
            sliderParams.topMargin=dp(a,23);sliderParams.leftMargin=dp(a,30);sliderParams.rightMargin=dp(a,30);
            ruler.addView(slider.view,sliderParams);ruler.addView(apertureText,new FrameLayout.LayoutParams(-1,dp(a,23),Gravity.TOP));
            root.addView(ruler,new LinearLayout.LayoutParams(-1,dimension(source,"e2p")));
            sync(enabled,index,aperture);
            View shutter=findCamera(a,"bottom_action_container");if(shutter==null)throw new IllegalStateException("Original shutter container absent");
            int[] where=new int[2],origin=new int[2];shutter.getLocationInWindow(where);content.getLocationInWindow(origin);
            int height=dp(a,24)+dimension(source,"dwi")+dimension(source,"e2p");
            FrameLayout.LayoutParams params=new FrameLayout.LayoutParams(-1,height,Gravity.TOP);
            params.topMargin=Math.max(0,where[1]-origin[1]-height);
            hide(findCamera(a,"tip_base_layout"));hide(findCamera(a,"mode_select_layout"));hide(findCamera(a,"zoom_toggle_button_layout"));
            outside=new View(a);outside.setTag("leica-original-bokeh-dismiss");
            View preview=findCamera(a,"preview_surface_view");
            int[] previewAt=new int[2];if(preview!=null)preview.getLocationInWindow(previewAt);
            FrameLayout.LayoutParams dismissParams=new FrameLayout.LayoutParams(-1,Math.max(0,params.topMargin-previewAt[1]+origin[1]),Gravity.TOP);
            dismissParams.topMargin=Math.max(0,previewAt[1]-origin[1]);
            outside.setOnTouchListener((v,event)->{if(event.getActionMasked()==android.view.MotionEvent.ACTION_DOWN)MAIN.post(this::close);return false;});
            maintainHidden=()->{
                if(closed)return true;
                View tip=findCamera(activity,"tip_base_layout");if(tip!=null&&!hidden.contains(tip))hide(tip);
                for(View view:hidden)if(view.getVisibility()==View.VISIBLE)view.setVisibility(View.INVISIBLE);
                return true;
            };
            content.getViewTreeObserver().addOnPreDrawListener(maintainHidden);
            content.addView(outside,dismissParams);content.addView(root,params);button.setVisibility(View.INVISIBLE);
            root.setFocusableInTouchMode(true);root.requestFocus();
            root.setOnKeyListener((v,key,event)->{if(key!=android.view.KeyEvent.KEYCODE_BACK)return false;if(event.getAction()==android.view.KeyEvent.ACTION_UP)close();return true;});
            root.post(()->{if(!closed){View card=cards.get(this.enabled?this.selected+1:0).view;scroll.smoothScrollTo(Math.max(0,card.getLeft()-(scroll.getWidth()-card.getWidth())/2),0);}});
        }
        void sync(boolean enabled,int index,float value) {
            if(closed||index<0||index>=options.size())return;this.enabled=enabled;this.selected=index;this.aperture=value;updating=true;
            try {
                float[] values=options.get(index).apertures;int selectedAperture=0;
                for(int i=0;i<values.length;i++)if(Float.floatToIntBits(values[i])==Float.floatToIntBits(value))selectedAperture=i;
                int ticks=(values.length-1)*3+1;
                slider.setValues(values.length,selectedAperture,dimension(source,ticks<20?"e38":ticks<40?"e39":"e3_"));slider.view.setEnabled(enabled);
                slider.view.setAlpha(enabled?1f:.45f);apertureText.setText("f"+number(value));
                for(int i=0;i<cards.size();i++){
                    View indicator=cards.get(i).get(source,"item_selected_indicator");
                    indicator.setVisibility(enabled&&i==index+1?View.VISIBLE:View.GONE);
                }
            }catch(Exception error){android.util.Log.e("LeicaFlavor","Original aperture widget update failed",error);}
            finally{updating=false;}
        }
        void flush(){MAIN.removeCallbacks(send);if(!closed&&!updating)send.run();}
        void hide(View view){if(view!=null){hidden.add(view);previousVisibility.add(view.getVisibility());view.setVisibility(View.INVISIBLE);}}
        void close(){if(closed)return;closed=true;MAIN.removeCallbacks(send);
            if(maintainHidden!=null&&content.getViewTreeObserver().isAlive())content.getViewTreeObserver().removeOnPreDrawListener(maintainHidden);
            if(root.getParent()==content)content.removeView(root);if(outside!=null&&outside.getParent()==content)content.removeView(outside);
            for(int i=0;i<hidden.size();i++)if(hidden.get(i).getVisibility()==View.INVISIBLE)hidden.get(i).setVisibility(previousVisibility.get(i));
            if(button.getParent()==content)button.setVisibility(View.VISIBLE);if(dismissed!=null)dismissed.run();}
    }
    private static void bindCard(OriginalLayout layout,Resources res,int icon,String focal,String label,boolean selected,Activity a) {
        ImageView image=(ImageView)layout.get(res,"item_image_view");image.setImageDrawable(res.getDrawable(icon,null));
        TextView text=(TextView)layout.get(res,"item_text_view");SpannableString value=new SpannableString(focal);
        int newline=focal.indexOf('\n');if(newline>0)value.setSpan(new RelativeSizeSpan(1.8f),0,newline,Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        text.setText(value);((TextView)layout.get(res,"name_text_view")).setText(label);
        View frame=layout.get(res,"makeups_container_wrapper");
        if(!focal.isEmpty()){
            Drawable background=res.getDrawable(res.getIdentifier("makeup_item_bg","drawable","com.android.camera"),null).mutate();
            if(background instanceof GradientDrawable)((GradientDrawable)background).setCornerRadius(dimension(res,"dwu"));
            frame.setBackground(background);frame.setClipToOutline(true);
        }
        View indicator=layout.get(res,"item_selected_indicator");
        Drawable selector=((ImageView)indicator).getDrawable();
        if(selector instanceof android.graphics.drawable.LayerDrawable)
            ((ImageView)indicator).setImageDrawable(((android.graphics.drawable.LayerDrawable)selector).getDrawable(1).getConstantState().newDrawable().mutate());
        indicator.setVisibility(selected&&!focal.isEmpty()?View.VISIBLE:View.GONE);
        layout.view.setMinimumHeight(dp(a,48));
    }
    private static final class OriginalLayout {
        final View view;final Map<Integer,View> ids=new HashMap<>();
        OriginalLayout(View view){this.view=view;rekey(view);}
        void rekey(View view){int id=view.getId();if(id!=View.NO_ID){if(ids.put(id,view)!=null)throw new IllegalStateException("Original XML duplicate id");view.setId(View.generateViewId());}
            if(view instanceof ViewGroup){ViewGroup group=(ViewGroup)view;for(int i=0;i<group.getChildCount();i++)rekey(group.getChildAt(i));}}
        View get(Resources resources,String name){View v=ids.get(resources.getIdentifier(name,"id","com.android.camera"));if(v==null)throw new IllegalStateException("Original XML view absent: "+name);return v;}
    }
    private static OriginalLayout inflate(LayoutInflater inflater,Resources res,int id,ViewGroup parent){return new OriginalLayout(inflater.inflate(res.getLayout(id),parent,false));}
    private static LayoutInflater originalInflater(Context context){
        LayoutInflater inflater=new LayoutInflater(context){
            @Override public LayoutInflater cloneInContext(Context next){return originalInflater(next);}
            @Override protected View onCreateView(String name,AttributeSet attrs)throws ClassNotFoundException{
                try{return createView(name,"android.widget.",attrs);}catch(ClassNotFoundException e){return super.onCreateView(name,attrs);}
            }};
        inflater.setFactory2(new LayoutInflater.Factory2(){
            @Override public View onCreateView(View parent,String name,Context c,AttributeSet attrs){return onCreateView(name,c,attrs);}
            @Override public View onCreateView(String name,Context c,AttributeSet attrs){
                if("com.android.camera.ui.AdaptiveTextView".equals(name))return new TextView(c,attrs);
                if("com.android.camera.ui.NormalRoundView".equals(name))return new FrameLayout(c,attrs);
                return null;
            }});return inflater;
    }
    private static Context sourceContext(Activity activity,Resources resources){return new ContextWrapper(activity){
        Resources.Theme theme;
        @Override public Resources getResources(){return resources;}
        @Override public android.content.res.AssetManager getAssets(){return resources.getAssets();}
        @Override public Resources.Theme getTheme(){if(theme==null){theme=resources.newTheme();theme.applyStyle(android.R.style.Theme_DeviceDefault_NoActionBar,true);}return theme;}
    };}
    private static int dimension(Resources r,String name){int id=r.getIdentifier(name,"dimen","com.android.camera");if(id==0)throw new IllegalStateException(name);return r.getDimensionPixelSize(id);}
    private static View findCamera(Activity a,String name){int id=a.getResources().getIdentifier(name,"id","com.android.camera");return id==0?null:a.findViewById(id);}
    private static int dp(Context context,float value){return Math.round(value*context.getResources().getDisplayMetrics().density);}
    private static String number(float value){return new BigDecimal(Float.toString(value)).stripTrailingZeros().toPlainString();}
}
