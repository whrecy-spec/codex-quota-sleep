// Windows-only acceptance driver for the unchanged, packaged WPF entry point.
// Usage: pass an extracted QuotaSleep.exe and the same private QA profile across two fresh processes.
using System; using System.IO; using System.Reflection; using System.Globalization; using System.Threading;
using System.Windows; using System.Windows.Controls; using System.Windows.Threading;
internal static class LocaleRelaunchFixture {
  [STAThread] static int Main(string[] args) {
    if(args.Length!=3 || (args[2]!="first" && args[2]!="reopen")) return 2;
    var dir=Path.GetFullPath(args[1]); if(!Path.GetFileName(dir).StartsWith("QuotaSleep-Locale-",StringComparison.Ordinal) || !Directory.Exists(dir)) return 2;
    bool first=args[2]=="first"; if(first && Directory.GetFileSystemEntries(dir).Length!=0) return 2;
    Environment.SetEnvironmentVariable("LOCALAPPDATA",dir); Environment.SetEnvironmentVariable("CODEX_HOME",Path.Combine(dir,"empty-codex"));
    var en=CultureInfo.GetCultureInfo("en-US"); Thread.CurrentThread.CurrentUICulture=en; CultureInfo.DefaultThreadCurrentUICulture=en;
    int code=1,ticks=0; var timer=new DispatcherTimer {Interval=TimeSpan.FromMilliseconds(200)};
    timer.Tick+=(s,e)=>{Window w=Application.Current==null?null:Application.Current.MainWindow;
      if(w==null){if(++ticks>100) throw new Exception("No test window");return;} timer.Stop();
      try {
        var lang=(ComboBox)w.FindName("LanguageChoice"); var next=(Button)w.FindName("Next");
        if(first) {
          if(lang.SelectedIndex!=0 || (string)next.Content!="Choose project folder")throw new Exception("FRESH AUTO EN");
          foreach(double width in new[]{850.0,640.0}) {
            w.Width=width;w.UpdateLayout();
            foreach(var id in new[]{"Next","LanguageChoice","Refresh"}){var el=(FrameworkElement)w.FindName(id);
              if(!el.IsVisible || el.ActualWidth<=0 || el.TranslatePoint(new Point(el.ActualWidth,0),w).X>w.ActualWidth+1)throw new Exception("Width: "+id);}
          }
          lang.SelectedIndex=1;w.UpdateLayout();
          if(lang.SelectedIndex!=1 || (string)next.Content=="Choose project folder")throw new Exception("LIVE SWITCH");
        }else{
          if(lang.SelectedIndex!=1 || (string)next.Content=="Choose project folder")throw new Exception("PERSIST ACROSS PROCESS");
          lang.SelectedIndex=0; w.UpdateLayout(); if((string)next.Content!="Choose project folder")throw new Exception("RETURN TO WINDOWS DEFAULT");
        }
        Console.WriteLine("PASS "+args[2]+": en-US UI culture in isolated process, no system setting changed."); code=0;
      }catch(Exception ex){Console.Error.WriteLine(ex);}finally{w.Close();}
    };
    timer.Start();
    Assembly.LoadFrom(Path.GetFullPath(args[0])).EntryPoint.Invoke(null,new object[]{new string[0]});
    return code;
  }
}
