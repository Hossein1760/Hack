package com.windowsrescue.app;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

public class MainActivity extends Activity {
    private final int bg = Color.rgb(16,24,39), panel = Color.rgb(29,42,61), mint = Color.rgb(80,214,176), pale = Color.rgb(224,233,244), muted = Color.rgb(170,184,204);
    @Override public void onCreate(Bundle b) { super.onCreate(b); getWindow().setStatusBarColor(bg); getWindow().setNavigationBarColor(bg); build(); }
    private GradientDrawable shape(int color, int radius) { GradientDrawable d = new GradientDrawable(); d.setColor(color); d.setCornerRadius(radius); return d; }
    private TextView text(String s, int size, int color, boolean bold) { TextView t = new TextView(this); t.setText(s); t.setTextSize(size); t.setTextColor(color); t.setGravity(Gravity.RIGHT); t.setTypeface(Typeface.create("sans-serif", bold ? Typeface.BOLD : Typeface.NORMAL)); t.setTextDirection(View.TEXT_DIRECTION_RTL); return t; }
    private void build() {
        ScrollView scroll = new ScrollView(this); scroll.setBackgroundColor(bg);
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL); root.setPadding(22,28,22,28); scroll.addView(root);
        TextView brand = text("⬡  WINDOWS RESCUE", 17, mint, true); brand.setGravity(Gravity.CENTER); root.addView(brand);
        TextView title = text("مرکز نجات ویندوز", 27, Color.WHITE, true); title.setPadding(0,30,0,4); root.addView(title);
        TextView sub = text("دستیار تشخیص و بازیابی دسترسی رایانه", 13, muted, false); root.addView(sub);
        card(root, "وضعیت اتصال", "این نسخه برای راهنمایی و ثبت وضعیت طراحی شده است. اتصال USB به‌تنهایی امکان دسترسی به حساب ویندوز را فراهم نمی‌کند.", "بررسی اتصال", () -> Toast.makeText(this,"برای ارتباط واقعی، رایانه باید ابزار همراه Windows Rescue را اجرا کند.",Toast.LENGTH_LONG).show());
        card(root, "شناسایی نسخه ویندوز", "راهنمای تشخیص Windows 7، 8، 8.1، 10 و 11", "مشاهده راهنما", () -> show("برای شناسایی نسخه ویندوز، در رایانه کلیدهای Win + R را بزنید، عبارت winver را وارد کنید و Enter بزنید."));
        card(root, "بازیابی حساب کاربری", "روش‌های رسمی بازیابی حساب محلی یا حساب Microsoft؛ بدون شکستن رمز", "راهنمای بازیابی", () -> show("حساب Microsoft: از صفحه رسمی account.live.com/password/reset استفاده کنید.\n\nحساب محلی: از دیسک بازنشانی رمز (در صورت ساخت قبلی)، پرسش‌های امنیتی (در نسخه‌های پشتیبانی‌شده) یا یک حساب مدیر مجاز استفاده کنید."));
        card(root, "محافظت از اطلاعات", "نکات پشتیبان‌گیری و حفظ فایل‌ها پیش از تعمیر سیستم", "مشاهده نکات", () -> show("پیش از نصب مجدد یا تغییرات پارتیشن، از فایل‌های مهم نسخه پشتیبان بگیرید. اگر درایو با BitLocker رمزگذاری شده، کلید بازیابی لازم است."));
        TextView note = text("نکته: این برنامه رمزها را استخراج یا دور نمی‌زند و به‌صورت خودکار وارد حساب ویندوز نمی‌شود. برای بازیابی دستگاه خودتان از روش‌های مجاز استفاده کنید.", 12, muted, false); note.setPadding(2,24,2,12); root.addView(note);
        setContentView(scroll);
    }
    private void card(LinearLayout root, String title, String desc, String action, Runnable r) {
        LinearLayout box = new LinearLayout(this); box.setOrientation(LinearLayout.VERTICAL); box.setPadding(18,18,18,18); box.setBackground(shape(panel,22));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1,-2); lp.topMargin=18; root.addView(box,lp);
        TextView h=text(title,18,Color.WHITE,true); box.addView(h);
        TextView d=text(desc,13,muted,false); d.setPadding(0,9,0,15); box.addView(d);
        TextView btn=text(action+"   ‹",14,bg,true); btn.setGravity(Gravity.CENTER); btn.setPadding(12,13,12,13); btn.setBackground(shape(mint,14)); box.addView(btn); btn.setOnClickListener(v->r.run());
    }
    private void show(String msg) { new android.app.AlertDialog.Builder(this).setTitle("Windows Rescue").setMessage(msg).setPositiveButton("متوجه شدم",(d,w)->{}).show(); }
}
