using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Text;
using System.Web.Script.Serialization;

// The desktop UI owns localization. Database states, hook decisions and diagnostic JSON never change language.
internal static class L {
    internal static readonly string SystemLanguage=CultureInfo.CurrentUICulture.Name;
    static readonly Dictionary<string,Dictionary<string,string>> catalog=Load();
    internal static string Mode {get{return LanguagePreference.Mode;}}
    internal static string Current {get{return Resolve(Mode,SystemLanguage);}}
    internal static IEnumerable<string> Keys {get{return catalog.Keys;}}
    static Dictionary<string,Dictionary<string,string>> Load(){
        using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("strings.json"))
        using(var r=new StreamReader(s,Encoding.UTF8))return new JavaScriptSerializer().Deserialize<Dictionary<string,Dictionary<string,string>>>(r.ReadToEnd());
    }
    internal static string Resolve(string mode,string systemLanguage){return LanguagePreference.Resolve(mode,systemLanguage);}
    internal static string T(string key) { Dictionary<string,string> pair;
        return catalog.TryGetValue(key,out pair)?pair[Current]:catalog["bridge.generic"][Current];
    }
    internal static void Initialize(string cache){LanguagePreference.Initialize(cache);}
    internal static bool Select(string value){return LanguagePreference.Select(value);}
}
internal sealed class UiException : IOException {
    internal readonly string Key;
    internal UiException(string key):base(L.T(key)){Key=key;}
}
