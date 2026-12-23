# Keep WebView JS interfaces and AndroidX components intact
-keepclassmembers class * {
    @android.webkit.JavascriptInterface <methods>;
}
-keep class com.jamilmollick.ashupworkjobhunter.** { *; }
