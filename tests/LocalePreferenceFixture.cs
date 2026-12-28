using System;
using System.IO;

// Standalone test of the same BCL-only implementation embedded in the WPF app.
// Supply a newly created empty temporary directory. Never point at a real profile.
internal static class LocalePreferenceFixture {
    static void Check(bool ok, string message){if(!ok)throw new Exception(message);}
    public static int Main(string[] args){
        var dir=args[0];if(!Directory.Exists(dir)||Directory.GetFileSystemEntries(dir).Length!=0)return 2;
        var path=Path.Combine(dir,"ui-language.txt");
        LanguagePreference.Initialize(dir);Check(LanguagePreference.Mode=="auto"&&!File.Exists(path),"clean first start");
        foreach(var c in new[]{"zh","zh-CN","zh-TW","zh-Hant-HK","ZH-cn"})Check(LanguagePreference.Resolve("auto",c)=="zh",c);
        foreach(var c in new[]{"en-US","en-GB","ja-JP","zho","",null})Check(LanguagePreference.Resolve("auto",c)=="en",c);
        Check(LanguagePreference.Select("en"),"save English");LanguagePreference.Initialize(dir);Check(LanguagePreference.Mode=="en"&&LanguagePreference.Resolve(LanguagePreference.Mode,"zh-CN")=="en","restore English");
        Check(LanguagePreference.Select("zh"),"save Chinese");LanguagePreference.Initialize(dir);Check(LanguagePreference.Mode=="zh"&&LanguagePreference.Resolve(LanguagePreference.Mode,"en-GB")=="zh","restore Chinese");
        Check(!LanguagePreference.Select("bad"),"reject invalid mode");Check(LanguagePreference.Select("auto"),"restore system");
        LanguagePreference.Initialize(dir);Check(LanguagePreference.Mode=="auto","auto after restart");
        File.WriteAllText(path,"corrupt!");LanguagePreference.Initialize(dir);Check(LanguagePreference.Mode=="auto","corrupt preference fallback");
        Check(Directory.GetFileSystemEntries(dir).Length==1,"no extra files");Console.WriteLine("PASS: native language policy and isolated preference lifecycle");return 0;
    }
}
