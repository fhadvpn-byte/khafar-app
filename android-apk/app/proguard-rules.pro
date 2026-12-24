# مكتبات قارئ SecuGen Hamster Pro 20 تُستدعى بالانعكاس ولا يجوز أن يحذفها R8.
-keep class com.alcorlink.** { *; }
-keep class SecuGen.** { *; }
-keep class nex_sdk.** { *; }
-dontwarn com.alcorlink.**
-dontwarn SecuGen.**
-dontwarn nex_sdk.**
