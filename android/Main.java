package in.spendright.replay;

import android.app.*;
import android.content.*;
import android.content.res.ColorStateList;
import android.graphics.*;
import android.graphics.drawable.*;
import android.net.Uri;
import android.os.*;
import android.text.InputType;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import static in.spendright.replay.Campaigns.*;

public final class Main extends Activity {
    private static final int INK=0xff281e1b, PAPER=0xfffff9f6, LABEL=0xff62514b,
        RUST=0xffa82c0b, PEACH=0xffffe1d5, LINE=0xffe9dad3, GREEN=0xff176244;
    private Campaigns db;
    private String product="Beginner camera";
    private int week=2, choice=-1;
    private boolean inspecting;
    private ScrollView scroll;
    private LinearLayout page;
    private final Random random = new Random();

    private int dp(float x) { return Math.round(getResources().getDisplayMetrics().density*x); }
    private GradientDrawable box(int color, int radius) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(dp(radius));
        return d;
    }
    private void put(LinearLayout container, View child, int top) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1,-2);
        p.topMargin=dp(top);
        container.addView(child, p);
    }
    private LinearLayout column() {
        LinearLayout v = new LinearLayout(this);
        v.setOrientation(LinearLayout.VERTICAL);
        return v;
    }
    private TextView label(String message, int size, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(message);
        t.setTextColor(color);
        t.setTextSize(size);
        t.setTypeface(Typeface.create(bold?"sans-serif-medium":"sans-serif", Typeface.NORMAL));
        t.setLineSpacing(0,1.05f);
        t.setIncludeFontPadding(false);
        return t;
    }
    private TextView text(LinearLayout parent, String message, int size, int color, boolean bold, int gap) {
        TextView t=label(message,size,color,bold);
        put(parent,t,gap);
        return t;
    }
    private Button action(String title, int bg, int color, View.OnClickListener handler) {
        Button b=new Button(this);
        b.setAllCaps(false);
        b.setTextSize(16);
        b.setTextColor(color);
        b.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        b.setGravity(Gravity.CENTER);
        b.setText(title);
        b.setMinHeight(dp(50));
        b.setPadding(dp(14),dp(11),dp(14),dp(11));
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x22422b20),box(bg,18),null));
        b.setStateListAnimator(null);
        b.setOnClickListener(handler);
        return b;
    }
    private void button(String title, boolean primary, View.OnClickListener handler) {
        put(page,action(title,primary?RUST:0xfff5eae4,primary?Color.WHITE:INK,handler),9);
    }
    private void divider(int gap) {
        View line=new View(this);
        line.setBackgroundColor(LINE);
        line.setMinimumHeight(dp(1));
        put(page,line,gap);
    }
    private void heading(String title) {
        TextView t=text(page,title,23,INK,true,21);
        if (Build.VERSION.SDK_INT >= 28) t.setAccessibilityHeading(true);
    }
    private static String percent(double value) {
        return String.format(Locale.ENGLISH,"%.1f%%",100*value);
    }
    private static String views(long value) { return indian(value)+" views"; }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (saved!=null) {
            product=saved.getString("product",product);
            week=saved.getInt("week",week);
            choice=saved.getInt("choice",choice);
            inspecting=saved.getBoolean("inspecting");
        }
        try { db=new Campaigns(getAssets().open("rehearsal.tsv")); }
        catch(IOException e) {
            setContentView(label("The rehearsal data is missing. Reinstall the app.",18,INK,true));
            return;
        }
        scroll=new ScrollView(this);
        scroll.setBackgroundColor(PAPER);
        scroll.setClipToPadding(true);
        page=column();
        page.setPadding(dp(20),dp(12),dp(20),dp(36));
        int maxWidth=Math.min(getResources().getDisplayMetrics().widthPixels,dp(600));
        scroll.addView(page,new FrameLayout.LayoutParams(maxWidth,-2,Gravity.CENTER_HORIZONTAL));
        if (Build.VERSION.SDK_INT>=30) {
            getWindow().setDecorFitsSystemWindows(false);
            scroll.setOnApplyWindowInsetsListener((v,wi)-> {
                Insets inset=wi.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                v.setPadding(inset.left,inset.top,inset.right,inset.bottom);
                ViewGroup.LayoutParams params=page.getLayoutParams();
                params.width=Math.min(getResources().getDisplayMetrics().widthPixels-inset.left-inset.right,dp(600));
                page.setLayoutParams(params);
                return wi;
            });
        }
        getWindow().setStatusBarColor(PAPER);
        getWindow().setNavigationBarColor(PAPER);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        setContentView(scroll);
        render();
        if (saved!=null) scroll.post(()->scroll.scrollTo(0,saved.getInt("scroll")));
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString("product",product);
        state.putInt("week",week);
        state.putInt("choice",choice);
        state.putBoolean("inspecting",inspecting);
        if (scroll!=null) state.putInt("scroll",scroll.getScrollY());
    }

    private void select(String product, int dateIndex) {
        this.product=product;
        week=dateIndex;
        inspecting=false;
        choice=-1;
        render();
    }
    private void chooseBrief() {
        String[] names=db.groups.keySet().toArray(new String[0]);
        new AlertDialog.Builder(this).setTitle("Pick a campaign")
            .setSingleChoiceItems(names,Arrays.asList(names).indexOf(product),(dialog,i)-> {
                dialog.dismiss();
                if (!names[i].equals(product)) select(names[i],week);
            }).setNegativeButton("Cancel",null).show();
    }
    private void chooseDate() {
        List<Replay> rows=db.groups.get(product);
        String[] items=new String[rows.size()];
        for(int i=0;i<items.length;i++) items[i]=rows.get(i).window();
        new AlertDialog.Builder(this).setTitle("Pick a 28-day window")
            .setSingleChoiceItems(items,week,(dialog,i)-> {
                dialog.dismiss();
                if (week!=i) select(product,i);
            }).setNegativeButton("Cancel",null).show();
    }
    private void surprise() {
        ArrayList<String> briefs=new ArrayList<>(db.groups.keySet());
        briefs.remove(product);
        String next=briefs.get(random.nextInt(briefs.size()));
        select(next,random.nextInt(db.groups.get(next).size()));
    }
    private void examples() {
        ArrayList<Replay> behind = new ArrayList<>();
        ArrayList<String> choices = new ArrayList<>();
        for (List<Replay> group : db.groups.values()) {
            for (Replay r : group) {
                if (r.views[0] < r.views[2]) {
                    behind.add(r);
                    choices.add(r.brief+" from "+r.start.format(DAY));
                }
            }
        }
        new AlertDialog.Builder(this).setTitle("When follower count won")
            .setItems(choices.toArray(new String[0]),(d,i)-> {
                Replay r=behind.get(i);
                product=r.brief;
                week=db.groups.get(product).indexOf(r);
                choice=2;
                inspecting=true;
                render();
            }).setNegativeButton("Cancel",null).show();
    }

    private void share(Replay r) {
        StringBuilder summary=new StringBuilder("Spend It Right\nOffline rehearsal, ₹10 lakh per plan\n");
        summary.append(r.brief).append(", ").append(r.window()).append("\n\n");
        for (int i=0;i<PLANS.length;i++)
            summary.append(PLANS[i]).append(" earned ").append(views(r.views[i])).append(".\n");
        summary.append("\nForecast range for Spend It Right was ").append(indian(Math.round(r.low)))
            .append(" to ").append(indian(Math.round(r.high))).append(" views. ")
            .append("These historical YouTube posts do not establish advertising impact.\n")
            .append("YouNiverse, Ribeiro and West (2021), CC BY 4.0. doi:10.5281/zenodo.4650046");
        Intent send=new Intent(Intent.ACTION_SEND).setType("text/plain")
            .putExtra(Intent.EXTRA_TEXT,summary.toString());
        startActivity(Intent.createChooser(send,"Share rehearsal summary"));
    }

    private void render() {
        page.removeAllViews();
        LinearLayout top=new LinearLayout(this);
        top.setGravity(Gravity.CENTER_VERTICAL);
        ImageView icon=new ImageView(this);
        icon.setImageResource(R.drawable.brand);
        top.addView(icon,dp(35),dp(35));
        TextView title=label("Spend It Right",18,INK,true);
        title.setPadding(dp(10),0,dp(4),0);
        top.addView(title,new LinearLayout.LayoutParams(0,-2,1));
        top.addView(action("Live planner",PEACH,RUST,v->connect()),-2,-2);
        put(page,top,0);
        divider(12);
        TextView tag=text(page,"OFFLINE REHEARSAL",12,RUST,true,19);
        tag.setLetterSpacing(.12f);
        text(page,"What would you do with ₹10 lakh?",28,INK,true,6);
        Replay r=db.groups.get(product).get(week);
        Button pick=action(product+"   ▾",0xfff5eae4,INK,v->chooseBrief());
        pick.setContentDescription("Change campaign, "+product);
        put(page,pick,15);
        Button date=action(r.window()+"   ▾",0xfff5eae4,INK,v->chooseDate());
        date.setContentDescription("Change dates, "+r.window());
        put(page,date,7);
        LinearLayout hero=column();
        hero.setBackground(box(0xffffded0,22));
        hero.setPadding(dp(18),dp(16),dp(18),dp(18));
        put(page,hero,13);
        text(hero,"Spend It Right forecast",14,0xff763417,true,0);
        text(hero,views(Math.round(r.forecast)),29,0xff722106,true,5);
        text(hero,"80% range   "+indian(Math.round(r.low))+" – "+indian(Math.round(r.high)),15,INK,false,5);
        text(hero,r.candidates+" eligible creators, 28 days",14,LABEL,false,7);
        if (choice < 0) {
            heading("Which plan will win?");
            text(page,"Choose a strategy to reveal the views earned by actual posts.",15,LABEL,false,6);
            for(int i=0;i<PLANS.length;i++) {
                final int k=i;
                button(PLANS[i],false,v->{ choice=k; render(); });
            }
            text(page,"The simple planner uses each creator’s usual views. Most followed pays the largest accounts first.",14,LABEL,false,11);
            button("Try a random campaign",true,v->surprise());
        } else {
            boolean best=r.views[choice]==r.maximum();
            TextView result=text(page,inspecting?"Follower count beat us":best?"Your pick finished first":"Another plan earned more",22,best?GREEN:RUST,true,20);
            result.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            for(int i=0;i<3;i++) {
                int color=i==choice?RUST:0xff635b78;
                String name=PLANS[i]+(i==choice && !inspecting?"  (your pick)":"");
                text(page,name+"   "+indian(r.views[i]),16,INK,true,13);
                ProgressBar bar=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
                bar.setMax(1000);
                bar.setProgress((int)Math.round(1000.0*r.views[i]/r.maximum()));
                bar.setProgressTintList(ColorStateList.valueOf(color));
                bar.setProgressBackgroundTintList(ColorStateList.valueOf(LINE));
                bar.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
                put(page,bar,2);
            }
            String where=r.inside()?"within":r.views[0]<r.low?"below":"above";
            text(page,"Spend It Right finished "+where+" its forecast range. "+(inspecting?"The most-followed plan led by "+views(r.views[2]-r.views[0])+" over Spend It Right.":best?"Your choice earned "+views(r.maximum())+".":"Your choice trailed by "+views(r.maximum()-r.views[choice])+"."),15,LABEL,false,10);
            button("Try another campaign",true,v->surprise());
            button("See all five dates",false,v->allDates());
            button("Share this result",false,v->share(r));
            scroll.post(()->scroll.smoothScrollTo(0,Math.max(0,hero.getTop()-dp(12))));
        }
        if (product.equals("Beginner camera")) text(page,"We picked the camera brief after comparing the products. Its results may look unusually strong.",14,LABEL,false,14);
        divider(22);
        heading("Across "+db.total+" campaigns");
        text(page,"Spend It Right beat follower count in "+db.wins+" of "+db.total+" replays. Only "+db.inside+" totals fell inside the 80% forecast range.",16,INK,false,8);
        if (db.total>db.wins+db.ties) button("Explore the "+(db.total-db.wins-db.ties)+" losses to follower count",false,v->examples());
        text(page,"The typical change versus the simple planner was "+percent(db.gain)+". The 95% interval runs from "+percent(db.lower)+" to "+percent(db.upper)+". A gain remains uncertain.",15,LABEL,false,10);
        text(page,"The rehearsal used written decision rules on "+db.groups.size()+" products and five overlapping start dates. These are historical YouTube views. They cannot tell us how many sales an ad would generate.",14,LABEL,false,12);
        text(page,"YouNiverse, Ribeiro and West (2021)\nCC BY 4.0, doi:10.5281/zenodo.4650046",13,LABEL,false,12);
        if (choice < 0) scroll.scrollTo(0,0);
    }

    private void allDates() {
        long[] sums=new long[3];
        StringBuilder lines=new StringBuilder();
        for(Replay r:db.groups.get(product)) {
            for(int i=0;i<3;i++) sums[i]+=r.views[i];
            long delta=r.views[0]-r.views[1];
            lines.append(r.start.format(DAY)).append("    ").append(delta<0?"−":delta==0?"":"+")
                .append(indian(Math.abs(delta))).append(" views\n");
        }
        lines.append("\nFive campaign totals\n");
        for(int i=0;i<3;i++) lines.append(PLANS[i]).append("   ").append(indian(sums[i])).append("\n");
        new AlertDialog.Builder(this).setTitle(product).setMessage("Spend It Right gain or loss against the simple planner by start date\n\n"+lines+"\nWindows overlap. The same upload can count in more than one replay.").setPositiveButton("Done",null).show();
    }

    private void connect() {
        EditText field=new EditText(this);
        field.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        field.setSingleLine(true);
        field.setSaveEnabled(false);
        field.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        field.setImeOptions(android.view.inputmethod.EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING);
        field.setHint("Paste the full link from your laptop");
        field.setContentDescription("Private planner link");
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Open the live planner")
            .setMessage("On the same trusted Wi-Fi, start the laptop server with --phone. Paste the private link it prints. Your browser will open the planner and may keep the link in history.")
            .setView(field).setPositiveButton("Open in browser",null).setNegativeButton("Cancel",null).create();
        dialog.setOnDismissListener(d->field.setText(""));
        dialog.show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            String link=field.getText().toString().trim();
            if (!Campaigns.localLink(link)) {
                field.setError("Use the exact private IPv4 link, including the port and key.");
                return;
            }
            try {
                startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(link)).addCategory(Intent.CATEGORY_BROWSABLE));
                dialog.dismiss();
            } catch(ActivityNotFoundException e) { field.setError("Install a browser to open the planner."); }
        });
    }
}
