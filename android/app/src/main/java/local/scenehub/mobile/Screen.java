package local.scenehub.mobile;

import android.app.Activity;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.*;
import android.widget.*;

abstract class Screen extends Activity {
    static final int BG=0xff101014, CARD=0xff202027, MUTED=0xffb5b5c1, RED=0xffde324b, LIGHT=0xffff7186;
    FrameLayout root;
    @Override protected void onCreate(Bundle saved){
        super.onCreate(saved);
        getWindow().setDecorFitsSystemWindows(false);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        root=new FrameLayout(this);
        root.setBackgroundColor(BG);
        root.setOnApplyWindowInsetsListener((view,insets)->{
            Insets i=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
            view.setPadding(i.left,i.top,i.right,i.bottom);
            return WindowInsets.CONSUMED;
        });
        setContentView(root);
    }
    void immersive(boolean on){
        WindowInsetsController c=getWindow().getInsetsController();
        if(c==null)return;
        c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        if(on)c.hide(WindowInsets.Type.systemBars());else c.show(WindowInsets.Type.systemBars());
    }
    int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    GradientDrawable box(int color,int border){
        GradientDrawable shape=new GradientDrawable();
        shape.setCornerRadius(dp(14));shape.setColor(color);if(border!=0)shape.setStroke(dp(1),border);return shape;
    }
    LinearLayout column(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;}
    void put(LinearLayout l,View v,int gap){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);
        p.topMargin=dp(gap);l.addView(v,p);
    }
    TextView label(String text,int size,int color,boolean bold){
        TextView t=new TextView(this);t.setText(text);t.setTextSize(size);t.setTextColor(color);
        if(bold)t.setTypeface(Typeface.DEFAULT_BOLD);return t;
    }
    Button action(String title,boolean main,View.OnClickListener click){
        Button b=new Button(this);b.setText(title);b.setAllCaps(false);b.setTextColor(Color.WHITE);b.setTextSize(15);
        b.setBackground(box(main?RED:CARD,0));b.setMinHeight(dp(50));b.setOnClickListener(click);return b;
    }
    EditText field(String hint,int type){
        EditText t=new EditText(this);t.setHint(hint);t.setContentDescription(hint);t.setHintTextColor(MUTED);t.setTextColor(Color.WHITE);
        t.setSingleLine();t.setInputType(type);t.setTextSize(16);t.setBackground(box(CARD,0xff373742));
        t.setPadding(dp(15),dp(14),dp(15),dp(14));return t;
    }
}
