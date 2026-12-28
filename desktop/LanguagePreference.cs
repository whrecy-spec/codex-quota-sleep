using System;
using System.IO;
using System.Text;

// Per-user preference only: never open a project, contact Codex, or change Windows settings.
internal static class LanguagePreference {
    static string file;
    internal static string Mode { get; private set; }
    internal static string Resolve(string mode,string systemLanguage) {
        if(mode=="zh"||mode=="en")return mode;
        return string.Equals(systemLanguage,"zh",StringComparison.OrdinalIgnoreCase)||
            (systemLanguage??"").StartsWith("zh-",StringComparison.OrdinalIgnoreCase)?"zh":"en";
    }
    internal static void Initialize(string cache){
        file=Path.Combine(cache,"ui-language.txt");
        Mode="auto";
        try{if(File.Exists(file)){string v=File.ReadAllText(file).Trim();if(v=="zh"||v=="en")Mode=v;}}
        catch(IOException){}catch(UnauthorizedAccessException){}
    }
    internal static bool Select(string value){
        if(value!="auto"&&value!="zh"&&value!="en")return false;
        Mode=value;
        string tmp=file+"."+Guid.NewGuid().ToString("N")+".tmp";
        try {Directory.CreateDirectory(Path.GetDirectoryName(file));File.WriteAllText(tmp,value,new UTF8Encoding(false));
            if(File.Exists(file))File.Replace(tmp,file,null);else File.Move(tmp,file);
            return true;
        }catch(IOException){return false;}catch(UnauthorizedAccessException){return false;}
        finally{try{File.Delete(tmp);}catch(IOException){}catch(UnauthorizedAccessException){}}
    }
}
