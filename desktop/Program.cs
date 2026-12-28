using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading;
using System.Diagnostics;
using System.Collections.Generic;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Threading;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Forms = System.Windows.Forms;

[assembly: AssemblyTitle("Quota Sleep · 额度守候")]
[assembly: AssemblyProduct("Quota Sleep")]
[assembly: AssemblyVersion("0.2.0.0")]
[assembly: AssemblyFileVersion("0.2.0.3")]
internal static class Program {
    internal static string Cache, AppDir;
    internal static bool QA=false;
    internal static JavaScriptSerializer Json = new JavaScriptSerializer();
    [STAThread] public static int Main(string[] args) {
        try {
            if (args.Length==2 && args[0]=="--qa" && Directory.Exists(args[1]) &&
                Path.GetFileName(args[1]).StartsWith("QuotaSleep-QA-",StringComparison.Ordinal) &&
                Directory.GetFileSystemEntries(args[1]).Length==0) {
                QA=true; Environment.SetEnvironmentVariable("LOCALAPPDATA",Path.GetFullPath(args[1]));
            }
            Cache=Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA") ??
                               Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"CodexQuotaSleep");
            if (!QA && args.Length!=0) return 2;
            L.Initialize(Cache);
            Assembly asm=Assembly.GetExecutingAssembly();
            string build;
            using(var r=new StreamReader(asm.GetManifestResourceStream("build.id"))) build=r.ReadToEnd().Trim();
            string apps=Path.Combine(Cache,"apps"); Directory.CreateDirectory(apps);
            AppDir=Path.Combine(apps,"v02-"+build);
            string sentinel=Path.Combine(AppDir,"complete.marker");
            if(!File.Exists(sentinel)) {
                string stage=Path.Combine(apps,"stage-"+Guid.NewGuid().ToString("N"));
                Directory.CreateDirectory(stage);
                using(var stream=asm.GetManifestResourceStream("payload.zip"))
                using(var zip=new ZipArchive(stream,ZipArchiveMode.Read)) {
                    foreach(var e in zip.Entries) {
                        string t=Path.GetFullPath(Path.Combine(stage,e.FullName));
                        if(!t.StartsWith(stage+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)) throw new UiException("boot.invalid");
                        if(e.Name.Length==0) {Directory.CreateDirectory(t);continue;}
                        Directory.CreateDirectory(Path.GetDirectoryName(t));
                        using(var src=e.Open())using(var dest=new FileStream(t,FileMode.CreateNew)) src.CopyTo(dest);
                    }
                }
                File.WriteAllText(Path.Combine(stage,"complete.marker"),build);
                try { Directory.Move(stage,AppDir); }
                catch(IOException) {if(!File.Exists(sentinel)) throw; Directory.Delete(stage,true);}
            }
            var app=new Application();
            var d=new Dashboard();
            if(QA) d.StartQA();
            return app.Run(d.win);
        } catch(Exception ex) {
            if(QA) {File.WriteAllText(Path.Combine(Cache,"qa-failed.txt"),ex.ToString());return 3;}
            MessageBox.Show(L.T("boot.failed")+ex.GetType().Name,L.T("brand.name"));return 1;
        }
    }
    internal static Dictionary<string,object> Call(string action,string root,int reserve,string mode) {
        var request=new Dictionary<string,object>{{"action",action},{"root",root},{"reserve",reserve},{"mode",mode}};
        var pi=new ProcessStartInfo(Path.Combine(AppDir,"python","python.exe"),"-I -B \""+Path.Combine(AppDir,"app","bridge.py")+"\"") {
            UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true,
            WorkingDirectory=AppDir,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8
        };
        using(var p=Process.Start(pi)) {
            // Python expects UTF-8 even on a non-UTF OEM console. Escape non-ASCII to ASCII JSON.
            var json=new JavaScriptSerializer();string raw=json.Serialize(request);var safe=new StringBuilder();
            foreach(char c in raw) {if(c>=127)safe.Append("\\u").Append(((int)c).ToString("x4"));else safe.Append(c);}
            p.StandardInput.WriteLine(safe.ToString());p.StandardInput.Close();
            var read=p.StandardOutput.ReadToEndAsync();var err=p.StandardError.ReadToEndAsync();
            if(!p.WaitForExit(26000)){try{p.Kill();}catch{}throw new UiException("error.timeout");}
            string s=read.Result;var unused=err.Result;
            if(string.IsNullOrWhiteSpace(s)) throw new UiException("error.component");
            var obj=json.Deserialize<Dictionary<string,object>>(s);
            if(!Convert.ToBoolean(obj["ok"])) { object code; throw new UiException(obj.TryGetValue("errorCode",out code) ? Convert.ToString(code) : "bridge.generic"); }
            return (Dictionary<string,object>)obj["data"];
        }
    }
}

internal class Dashboard {
    public Window win;
    string root="",kind="",state="",mode="all";int reserve=8;double observed=0;
    bool pending,reading,statusBusy,closing;int epoch=0;
    string recent=Path.Combine(Program.Cache,"last-project.txt");
    DispatcherTimer timer=new DispatcherTimer();
    T Get<T>(string n) where T:class {return (T)win.FindName(n);}
    void Show(string n,bool show) {Get<FrameworkElement>(n).Visibility=show?Visibility.Visible:Visibility.Collapsed;}
    void Say(string n,string s){Get<TextBlock>(n).Text=s;}
    void Label(string n,string s){Get<Button>(n).Content=s;}
    void Btn(string n,Action a){Get<Button>(n).Click+=(s,e)=>a();}
    void Toast(string s){Say("Notice",s);}
    static string F(Dictionary<string,object> d,string k){return Convert.ToString(d[k]);}
    static string Err(Exception x){var u=x.GetBaseException() as UiException;return u!=null?u.Key:"bridge.generic";}
    string quotaKey="quota.connecting", lastError="";
    Dictionary<string,object> lastQuota; DateTime lastRead;
    void ApplyLanguage() {
        foreach(var key in L.Keys)win.Resources[key]=L.T(key);
        win.Language=System.Windows.Markup.XmlLanguage.GetLanguage(L.Current=="zh"?"zh-CN":"en-US");
    }
    void ChooseLanguage(){
        int idx=Get<ComboBox>("LanguageChoice").SelectedIndex;
        if(idx<0)return;
        bool saved=L.Select(idx==1?"zh":idx==2?"en":"auto");
        ApplyLanguage();Render();if(kind=="error"&&lastError!="")Say("Body",L.T(lastError));
        PaintQuota();Toast(saved?L.T("footer.scope"):L.T("language.saveError"));
    }
    void PaintQuota(){
        foreach(var n in new[]{"Five","Week"}) {
            if(lastQuota==null){Say(n,"—");Say(n+"Time","");Get<ProgressBar>(n+"Bar").Value=0;continue;}
            string k=n.ToLowerInvariant();double v=Convert.ToDouble(lastQuota[k]);
            Say(n,Pc(v));Get<ProgressBar>(n+"Bar").Value=v;Say(n+"Time",L.T("quota.reset")+LocalTime(lastQuota[k+"Reset"],true));
        }
        Say("Updated",quotaKey!=""?L.T(quotaKey):L.T("quota.updated")+lastRead.ToString("HH:mm")+L.T("quota.shared"));
    }
    public Dashboard() {
        using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("dashboard.xaml"))win=(Window)XamlReader.Load(s);
        ApplyLanguage();
        var language=Get<ComboBox>("LanguageChoice");language.SelectedIndex=L.Mode=="zh"?1:L.Mode=="en"?2:0;
        language.SelectionChanged+=(s,e)=>ChooseLanguage();
        Btn("Next",Next);Btn("Refresh",Quota);Btn("Change",Pick);Btn("Review",Trust);
        Btn("Save",()=>ChangeSettings()); Btn("Remove",Remove);Btn("CancelWait",Cancel);
        Btn("Mark",()=>{try{Clipboard.SetText("[quota-sleep]\r\n");Toast(L.T("notice.copied"));}catch{Toast(L.T("notice.clipboard"));}});
        Btn("Demo",Demo);Btn("History",Timeline);
        timer.Interval=TimeSpan.FromSeconds(8);timer.Tick+=(s,e)=>{if((kind=="managed"||kind=="adopted")&&!pending&&!statusBusy)Status(false);};
        win.Loaded+=(s,e)=>{
            if(Program.QA)return;
            if(File.Exists(recent)){try{string r=File.ReadAllText(recent);if(Directory.Exists(r))Select(r);}catch{ }}
            Quota();timer.Start();
        };
        win.Closing+=(s,e)=>{closing=true;timer.Stop();};
    }
    void Work(Func<Dictionary<string,object>> fn,Action<Dictionary<string,object>> done,Action<string> fail) {
        ThreadPool.QueueUserWorkItem(delegate {
            try{var d=fn();if(!closing)win.Dispatcher.BeginInvoke(new Action(()=>{if(!closing)done(d);}));}
            catch(Exception ex){var m=Err(ex);if(!closing)win.Dispatcher.BeginInvoke(new Action(()=>{if(!closing)fail(m);}));}
        });
    }
    string LocalTime(object s,bool date) {
        var d=new DateTime(1970,1,1,0,0,0,DateTimeKind.Utc).AddSeconds(Convert.ToDouble(s)).ToLocalTime();
        return d.ToString(date?"MM-dd HH:mm":"HH:mm");
    }
    void Quota(){
        if(reading)return; reading=true;Get<Button>("Refresh").IsEnabled=false;quotaKey="quota.reading";PaintQuota();
        Work(()=>Program.Call("quota","",8,"all"),d=>{
            reading=false;Get<Button>("Refresh").IsEnabled=true;
            lastQuota=d;lastRead=DateTime.Now;quotaKey="";PaintQuota();
        },m=>{reading=false;Get<Button>("Refresh").IsEnabled=true;lastQuota=null;quotaKey=m;PaintQuota();});
    }
    void Pick(){using(var d=new Forms.FolderBrowserDialog()){d.Description=L.T("folder.choose");d.ShowNewFolderButton=false;if(Directory.Exists(root))d.SelectedPath=root;if(d.ShowDialog()==Forms.DialogResult.OK)Select(d.SelectedPath);}}
    void Select(string r){if(pending)return;epoch++;root=Path.GetFullPath(r);kind="loading";state="";observed=0;Render();Status(true);}
    void Status(bool initial) {
        var r=root;int guard=epoch;if(r=="")return;
        statusBusy=true;Work(()=>Program.Call("snapshot",r,8,"all"),d=>{if(guard!=epoch)return;statusBusy=false;if(pending)return;Apply(d,initial);},
            m=>{if(guard!=epoch)return;statusBusy=false;kind="error";lastError=m;Render();Say("Body",L.T(m));});
    }
    void Apply(Dictionary<string,object>d,bool load){
        kind=F(d,"kind");state=F(d,"state");observed=Convert.ToDouble(d["observed"]);reserve=Convert.ToInt32(d["reserve"]);mode=F(d,"mode");
        if(load){Get<ComboBox>("Mode").SelectedIndex=mode=="marked"?1:0;Get<TextBox>("Reserve").Text=reserve.ToString();}Render();
    }
    void Render(){
        bool selected=root!="",managed=kind=="managed"||kind=="adopted",fresh=kind=="new"||kind=="adoptable",foreign=kind=="foreign",legacy=kind=="legacy";
        Show("Guide",!selected);Show("FolderBox",selected);Say("Folder",root);Show("Change",selected);Show("Settings",fresh||managed);Show("Save",managed);
        Show("History",selected);Show("Review",managed);Show("Mark",managed&&mode=="marked");Show("Remove",managed);Show("CancelWait",managed&&(state=="holding"||state=="quota unavailable"||state=="stale wait"));
        Show("Next",!managed||observed==0||state=="holding"||state=="quota unavailable"||state=="stale wait");
        Get<Button>("Next").IsEnabled=!pending&&kind!="loading";Get<Button>("Change").IsEnabled=!pending;
        foreach(var n in new[]{"Save","Review","Remove","CancelWait"})Get<Button>(n).IsEnabled=!pending;
        if(!selected){Say("Headline",L.T("project.select"));Say("Body",L.T("project.intro"));Label("Next",L.T("action.pick"));Say("Detail",L.T("project.scope"));}
        else if(fresh){Say("Headline",L.T("project.enable"));Say("Body",L.T("project.files"));Label("Next",L.T("action.enable"));Say("Detail",L.T("project.confirm"));if(kind=="adoptable"){Say("Headline",L.T("project.exists"));Say("Body",L.T("project.adopt"));Label("Next",L.T("action.adopt"));Say("Detail",L.T("project.adoptScope"));}}
        else if(managed){bool waiting=state=="holding",bad=state=="quota unavailable";Say("Headline",observed==0?L.T("state.pending"):waiting?L.T("state.holding"):bad?L.T("state.unavailable"):state=="cancelled"?L.T("state.cancelled"):state=="stopped unavailable"?L.T("state.stopped"):state=="stale wait"?L.T("state.stale"):state=="timed out"?L.T("state.timeout"):state=="released"?L.T("state.released"):L.T("state.callback"));
            Say("Body",observed==0?L.T("help.trust"):waiting?L.T("help.wait"):bad?L.T("help.unavailable"):L.T("help.last")+LocalTime(observed,true)+L.T("separator.sentence")+(mode=="all"?L.T("help.modeAll"):L.T("help.modeMarked")));
            if(kind=="adopted"&&observed==0)Say("Body",L.T("help.adopted"));Label("Next",waiting||bad||state=="stale wait"?L.T("action.stop"):L.T("action.check"));Say("Detail",observed==0?L.T("help.session"):L.T("help.callback"));}
        else if(foreign||legacy){Say("Headline",legacy?L.T("project.legacy"):L.T("project.foreign"));Say("Body",legacy?L.T("help.legacy"):L.T("help.foreign"));Label("Next",L.T("action.another"));Say("Detail",L.T("help.unchanged"));}
        else {Say("Headline",kind=="loading"?L.T("state.loading"):L.T("state.error"));Say("Body","");Label("Next",L.T("action.reselect"));Say("Detail",L.T("help.notActive"));}
    }
    bool Pref(out int pct,out string m){m=Get<ComboBox>("Mode").SelectedIndex==1?"marked":"all";if(!Int32.TryParse(Get<TextBox>("Reserve").Text,out pct)||pct<1||pct>30){Toast(L.T("error.reserve"));return false;}return true;}
    bool Ask(string s){return MessageBox.Show(win,s,L.T("brand.name"),MessageBoxButton.OKCancel,MessageBoxImage.Question,MessageBoxResult.Cancel)==MessageBoxResult.OK;}
    void Act(string a,int p,string m,Action<Dictionary<string,object>> done){if(pending)return;pending=true;epoch++;Render();string r=root;
        Work(()=>Program.Call(a,r,p,m),d=>{pending=false;statusBusy=false;done(d);Render();},err=>{pending=false;statusBusy=false;Render();Toast(L.T(err));});}
    void Next(){if(kind=="new"||kind=="adoptable"){int p;string m;if(!Pref(out p,out m))return;
            if(kind=="adoptable"){if(Ask(L.T("confirm.adopt")+root))Enable(p,m);return;}if(!Ask(L.T("confirm.enable")+root+L.T("confirm.files")))return;Enable(p,m);}
        else if(kind=="managed"||kind=="adopted"){if(state=="holding"||state=="quota unavailable"||state=="stale wait")Cancel();else Status(true);} else Pick();}
    void Enable(int p,string m){Act("attach",p,m,d=>{Apply(d,true);try{File.WriteAllText(recent,root,Encoding.UTF8);}catch{}Toast(kind=="adopted"?L.T("notice.adopted"):L.T("notice.enabled"));});}
    void ChangeSettings(){int p;string m;if(!Pref(out p,out m))return;Act("settings",p,m,d=>{Apply(d,true);Toast(L.T("notice.saved"));});}
    void Trust(){if(!Ask(L.T("confirm.review")))return;
        try{Clipboard.SetText("/hooks");}catch{}Act("review",reserve,mode,d=>Toast(L.T("notice.review")));}
    void Cancel(){if(Ask(L.T("confirm.cancel")))Act("cancel",reserve,mode,d=>{Toast(L.T("notice.cancelPrefix")+F(d,"cancelled")+L.T("notice.cancelSuffix"));Status(false);});}
    void Remove(){if(state=="holding"||state=="quota unavailable"||state=="stale wait"){Toast(L.T("help.stopFirst"));return;}
        if(Ask(kind=="adopted"?L.T("confirm.unmanage"):L.T("confirm.remove")+root+L.T("confirm.removeScope")))
            Act("detach",reserve,mode,d=>{Apply(d,true);try{if(File.Exists(recent)&&File.ReadAllText(recent)==root)File.Delete(recent);}catch{}Toast(kind=="adoptable"?L.T("notice.restored"):L.T("notice.removed"));});}
    static readonly Dictionary<string,string> Events=new Dictionary<string,string>{
        {"holding","event.holding"},{"sample","event.sample"},{"expired_reading","event.expired"},
        {"provider_unavailable","event.unavailable"},{"provider_recovered","event.recovered"},{"released","event.released"},
        {"cancelled","event.cancelled"},{"timed_out","event.timeout"},{"stopped_unavailable","event.stopped"}
    };
    static string Pc(object v){return v==null?"—":Convert.ToDouble(v).ToString("0.#")+"%";}
    void Timeline(){
        var r=root;int guard=epoch;if(r=="")return;
        Work(()=>Program.Call("timeline",r,8,"all"),d=>{if(guard==epoch)ShowTimeline(d);},m=>Toast(L.T(m)));
    }
    void ShowTimeline(Dictionary<string,object> data){
        var dlg=new Window{Title=L.T("history.title"),Owner=win,Width=660,Height=450,MinWidth=440,MinHeight=270,
            WindowStartupLocation=WindowStartupLocation.CenterOwner,FontFamily=win.FontFamily,FontSize=14};
        var shell=new DockPanel{Margin=new Thickness(16)};dlg.Content=shell;
        var caption=new TextBlock{Text=L.T("history.caption"),TextWrapping=TextWrapping.Wrap,Margin=new Thickness(0,0,0,10)};
        DockPanel.SetDock(caption,Dock.Top);shell.Children.Add(caption);
        var foot=new DockPanel{Margin=new Thickness(0,10,0,0)};DockPanel.SetDock(foot,Dock.Bottom);shell.Children.Add(foot);
        var save=new Button{Content=L.T("history.export"),Padding=new Thickness(10,5,10,5)};
        var note=new TextBlock{TextWrapping=TextWrapping.Wrap,VerticalAlignment=VerticalAlignment.Center,Margin=new Thickness(10,0,0,0)};
        foot.Children.Add(save);foot.Children.Add(note);
        var lines=new List<string>();
        foreach(var item in (System.Collections.IEnumerable)data["events"]){
            var x=(Dictionary<string,object>)item;string label;
            if(!Events.TryGetValue(F(x,"event"),out label))continue;
            string at=DateTimeOffset.FromUnixTimeSeconds(Convert.ToInt64(x["at"])).LocalDateTime.ToString("MM-dd HH:mm:ss");
            lines.Add(at+"   "+L.T(label)+L.T("history.turn")+F(x,"turn")+" / "+(F(x,"stage")=="tool"?L.T("history.tool"):L.T("history.submit"))+" #"+F(x,"call")+
                (x["five"]!=null?L.T("history.five")+Pc(x["five"])+L.T("history.week")+Pc(x["week"]):""));
        }
        lines.Reverse();var list=new ListBox{ItemsSource=lines,BorderThickness=new Thickness(0)};
        if(lines.Count==0){list.ItemsSource=new[]{L.T("history.empty")};save.IsEnabled=false;}
        shell.Children.Add(list);
        save.Click+=(s,e)=>{var pick=new Microsoft.Win32.SaveFileDialog{FileName="quota-sleep-diagnostics.json",DefaultExt=".json",Filter="JSON (*.json)|*.json"};
            if(pick.ShowDialog(dlg)!=true)return;
            try{WriteReport(pick.FileName,data);note.Text=L.T("history.saved");}catch(IOException){note.Text=L.T("history.failed");}catch(UnauthorizedAccessException){note.Text=L.T("history.denied");}
        };
        dlg.ShowDialog();
    }
    static void WriteReport(string path,Dictionary<string,object> data){
        File.WriteAllText(path,new JavaScriptSerializer().Serialize(data),new UTF8Encoding(false));
    }
    void Demo(){var b=Get<Button>("Demo");b.IsEnabled=false;Toast(L.T("demo.wait"));var t=new DispatcherTimer{Interval=TimeSpan.FromSeconds(3)};t.Tick+=(s,e)=>{t.Stop();b.IsEnabled=true;Toast(L.T("demo.ready"));};t.Start();}
    void Shot(string name){win.UpdateLayout();var bmp=new RenderTargetBitmap((int)win.ActualWidth,(int)win.ActualHeight,96,96,PixelFormats.Pbgra32);bmp.Render(win);
        var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(bmp));using(var s=File.Create(Path.Combine(Program.Cache,name+".png")))png.Save(s);}
    public void StartQA(){
        win.ContentRendered+=(s,e)=>{try{
            string initialMode=L.Mode;
            var menu=Get<ComboBox>("LanguageChoice");
            if(menu.SelectedIndex!=0||initialMode!="auto")throw new Exception("first run should use system language");
            if(Get<Button>("Refresh").Content.ToString()!=(L.Resolve("auto",System.Globalization.CultureInfo.CurrentUICulture.Name)=="en"?"Refresh quota":"刷新额度"))throw new Exception("system locale not reflected in UI");
            if(L.Resolve("auto","zh-TW")!="zh"||L.Resolve("auto","en-GB")!="en"||L.Resolve("auto","ja-JP")!="en"||L.Resolve("en","zh-CN")!="en")throw new Exception("culture fallback");
            menu.SelectedIndex=2;win.UpdateLayout();
            if(Get<Button>("Refresh").Content.ToString()!="Refresh quota"||Get<TextBlock>("Headline").Text!="Choose a project to protect")throw new Exception("English first-run UI");
            Shot("first-run-en");
            L.Initialize(Program.Cache);if(L.Mode!="en")throw new Exception("English preference not persisted");
            menu.SelectedIndex=1;win.UpdateLayout();
            if(Get<Button>("Refresh").Content.ToString()!=L.T("quota.refresh")||L.Mode!="zh")throw new Exception("Chinese switch");
            Shot("first-run");string rp=Path.Combine(Program.Cache,"新手 测试项目");Directory.CreateDirectory(rp);root=rp;Apply(Program.Call("snapshot",root,8,"all"),true);
            if(kind!="new")throw new Exception("first project state");Shot("setup");
            Apply(Program.Call("attach",root,8,"all"),true);if(kind!="managed"||observed!=0)throw new Exception("trust state");Shot("configured");
            string hookFile=Path.Combine(rp,".codex","hooks.json"),before=File.ReadAllText(hookFile);
            Get<TextBox>("Reserve").Text="17";menu.SelectedIndex=2;win.UpdateLayout();
            if(Get<TextBox>("Reserve").Text!="17"||File.ReadAllText(hookFile)!=before||Get<TextBlock>("Headline").Text!="Configured · waiting for the first Codex callback")throw new Exception("live switch altered project or form state");
            Shot("configured-en");
            Apply(Program.Call("settings",root,12,"marked"),true);if(reserve!=12||mode!="marked")throw new Exception("settings");
            var bad=false;try{Program.Call("settings",root,77,"marked");}catch{bad=true;}if(!bad)throw new Exception("range");
            var report=Program.Call("timeline",root,8,"all");
            string output=Path.Combine(Program.Cache,"sample-report.json");WriteReport(output,report);
            var result=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(File.ReadAllText(output,Encoding.UTF8));
            if(Convert.ToInt32(result["schema"])!=1||!result.ContainsKey("events"))throw new Exception("report export");
            menu.SelectedIndex=0;L.Initialize(Program.Cache);if(L.Mode!="auto")throw new Exception("system preference not restored");
            Apply(Program.Call("detach",root,8,"all"),true);if(kind!="new")throw new Exception("detach");
            File.WriteAllText(Path.Combine(Program.Cache,"qa-passed.txt"),"real executable rendered + isolated project service round trip; no trust/model/account call.");win.Close();
        }catch(Exception ex){File.WriteAllText(Path.Combine(Program.Cache,"qa-failed.txt"),ex.ToString());Application.Current.Shutdown(3);}};
    }
}
