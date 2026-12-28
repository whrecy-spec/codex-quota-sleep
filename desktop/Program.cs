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
[assembly: AssemblyFileVersion("0.2.0.2")]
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
                        if(!t.StartsWith(stage+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)) throw new IOException("安装资源无效。");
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
            MessageBox.Show("无法打开额度守候。请确认本机有可用空间，或将应用重新复制后再试。\n"+ex.Message,"额度守候");return 1;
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
            if(!p.WaitForExit(26000)){try{p.Kill();}catch{}throw new IOException("连接超时。请打开并登录官方 Codex，再点刷新。");}
            string s=read.Result;var unused=err.Result;
            if(string.IsNullOrWhiteSpace(s)) throw new IOException("本机组件未启动，请重新打开额度守候。");
            var obj=json.Deserialize<Dictionary<string,object>>(s);
            if(!Convert.ToBoolean(obj["ok"]))throw new IOException(Convert.ToString(obj["error"]));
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
    static string Err(Exception x){return x is AggregateException ? x.GetBaseException().Message : x.Message;}
    public Dashboard() {
        using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("dashboard.xaml"))win=(Window)XamlReader.Load(s);
        Btn("Next",Next);Btn("Refresh",Quota);Btn("Change",Pick);Btn("Review",Trust);
        Btn("Save",()=>ChangeSettings()); Btn("Remove",Remove);Btn("CancelWait",Cancel);
        Btn("Mark",()=>{try{Clipboard.SetText("[quota-sleep]\r\n");Toast("已复制。粘贴到任务第一行，下一行写任务。");}catch{Toast("未能使用剪贴板；可手动在第一行写 [quota-sleep]。");}});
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
        if(reading)return; reading=true;Get<Button>("Refresh").IsEnabled=false;Say("Updated","正在读取官方 Codex 的账户额度…");
        Work(()=>Program.Call("quota","",8,"all"),d=>{
            reading=false;Get<Button>("Refresh").IsEnabled=true;
            foreach(var n in new[]{"Five","Week"}){var k=n.ToLowerInvariant();var v=Convert.ToDouble(d[k]);Say(n,v.ToString("0.#")+"%");Get<ProgressBar>(n+"Bar").Value=v;Say(n+"Time","重置 "+LocalTime(d[k+"Reset"],true));}
            Say("Updated","上次读取 "+DateTime.Now.ToString("HH:mm")+" · 账户内的所有任务共享额度");
        },m=>{reading=false;Get<Button>("Refresh").IsEnabled=true;Say("Updated",m);foreach(var n in new[]{"Five","Week"}){Say(n,"—");Say(n+"Time","");Get<ProgressBar>(n+"Bar").Value=0;}});
    }
    void Pick(){using(var d=new Forms.FolderBrowserDialog()){d.Description="选择你在 Codex 中打开的项目文件夹";d.ShowNewFolderButton=false;if(Directory.Exists(root))d.SelectedPath=root;if(d.ShowDialog()==Forms.DialogResult.OK)Select(d.SelectedPath);}}
    void Select(string r){if(pending)return;epoch++;root=Path.GetFullPath(r);kind="loading";state="";observed=0;Render();Status(true);}
    void Status(bool initial) {
        var r=root;int guard=epoch;if(r=="")return;
        statusBusy=true;Work(()=>Program.Call("snapshot",r,8,"all"),d=>{if(guard!=epoch)return;statusBusy=false;if(pending)return;Apply(d,initial);},
            m=>{if(guard!=epoch)return;statusBusy=false;kind="error";Render();Say("Body",m);});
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
        if(!selected){Say("Headline","先选一个要守候的项目");Say("Body","选你在 Codex 里打开的文件夹。接入后，额度低时任务在原地等，恢复后再继续。");Label("Next","选择项目文件夹");Say("Detail","不改全局设置，也不碰其他项目。");}
        else if(fresh){Say("Headline","为这个项目开启守候？");Say("Body","只在下方目录中创建两份接入文件。不需要为每个会话重新安装。");Label("Next","开启项目守候");Say("Detail","开启后需本人在 Codex 中确认权限，可随时移除。");if(kind=="adoptable"){Say("Headline","这个项目已经配置过");Say("Body","兼容的旧配置可以直接沿用。不会改写接入文件，原先已授予的信任也无需重做。");Label("Next","沿用现有接入");Say("Detail","只在本机保存你选择的模式和阈值。不接管正在运行且未启用守候的任务。");}}
        else if(managed){bool waiting=state=="holding",bad=state=="quota unavailable";Say("Headline",observed==0?"已配置，等待 Codex 首次接入":waiting?"额度不足，正在等恢复":bad?"暂时无法读取额度":state=="cancelled"?"本次等待已停止":state=="stopped unavailable"?"本次守候已停止：读不到额度":state=="stale wait"?"等待记录已过期，当前状态未知":state=="timed out"?"本次等待已超时":state=="released"?"额度恢复，已放行原任务":"已收到 Codex 回调");
            Say("Body",observed==0?"首次请打开官方确认窗口，粘贴 /hooks，分别核对并信任两项。确认后回到原项目，正常发下一条任务。":waiting?"当前任务正在本机等待。保持电脑唤醒与网络连接，无需发送“继续”。":bad?"请检查登录与网络。若连续读取失败，任务会停止而不是假装恢复。":"最近一次收到守候请求："+LocalTime(observed,true)+"。"+(mode=="all"?"此项目的新任务无需手写标记。":"只有第一行带 [quota-sleep] 的任务才会守候。"));
            if(kind=="adopted"&&observed==0)Say("Body","已有接入保持不变。请回到原会话正常发送下一条任务；若此前已授权，无需重复确认。");Label("Next",waiting||bad||state=="stale wait"?"停止等待":"检查接入状态");Say("Detail",observed==0?"已经确认但仍没反应？不必重启 Codex；先等当前任务结束，再在这个项目新开会话。":"这是最近一次回调，不代表所有已打开的会话都已加载。面板关闭也不影响守候。");}
        else if(foreign||legacy){Say("Headline",legacy?"检测到旧版接入":"此项目已有其他配置");Say("Body",legacy?"旧版守候仍保留，已信任的配置不会被本程序替换。可先在另一个项目体验新版。":"为免覆盖现有工具，本次未写入任何东西。可选择其他项目。");Label("Next","选择其他项目");Say("Detail","原配置保持不变。");}
        else {Say("Headline",kind=="loading"?"正在查看项目…":"未能读取项目");Say("Body","");Label("Next","重新选择");Say("Detail","未确认接入前不会显示为已生效。");}
    }
    bool Pref(out int pct,out string m){m=Get<ComboBox>("Mode").SelectedIndex==1?"marked":"all";if(!Int32.TryParse(Get<TextBox>("Reserve").Text,out pct)||pct<1||pct>30){Toast("请输入 1 到 30 的整数，例如 8。");return false;}return true;}
    bool Ask(string s){return MessageBox.Show(win,s,"额度守候",MessageBoxButton.OKCancel,MessageBoxImage.Question,MessageBoxResult.Cancel)==MessageBoxResult.OK;}
    void Act(string a,int p,string m,Action<Dictionary<string,object>> done){if(pending)return;pending=true;epoch++;Render();string r=root;
        Work(()=>Program.Call(a,r,p,m),d=>{pending=false;statusBusy=false;done(d);Render();},err=>{pending=false;statusBusy=false;Render();Toast(err);});}
    void Next(){if(kind=="new"||kind=="adoptable"){int p;string m;if(!Pref(out p,out m))return;
            if(kind=="adoptable"){if(Ask("沿用这个项目现有的守候配置？本机只保存模式和阈值，不会改写原配置。\n\n"+root))Enable(p,m);return;}if(!Ask("仅为以下项目开启守候？\n\n"+root+"\n\n将新增 .codex/hooks.json 和 .codex/quota-sleep.receipt。首次信任由你完成，不会结束任何会话。"))return;Enable(p,m);}
        else if(kind=="managed"||kind=="adopted"){if(state=="holding"||state=="quota unavailable"||state=="stale wait")Cancel();else Status(true);} else Pick();}
    void Enable(int p,string m){Act("attach",p,m,d=>{Apply(d,true);try{File.WriteAllText(recent,root,Encoding.UTF8);}catch{}Toast(kind=="adopted"?"已沿用已有接入。回到原会话即可。":"项目设置已写入。下一步：亲自在官方窗口核对权限。");});}
    void ChangeSettings(){int p;string m;if(!Pref(out p,out m))return;Act("settings",p,m,d=>{Apply(d,true);Toast("设置已保存，无需重新安装或再次确认相同的接入配置。");});}
    void Trust(){if(!Ask("将打开官方 Codex 确认窗口，不会自动同意任何权限。\n\n将复制 /hooks。请粘贴到官方窗口并回车，核对 UserPromptSubmit 与 PreToolUse，只信任你认可的两项。完成后关掉该窗口即可。"))return;
        try{Clipboard.SetText("/hooks");}catch{}Act("review",reserve,mode,d=>Toast("已请求打开官方窗口。请粘贴或输入 /hooks 并亲自确认。"));}
    void Cancel(){if(Ask("停止所选项目里当前正在等待的任务？不会购买额度，也不会结束其他项目。"))Act("cancel",reserve,mode,d=>{Toast("已发出停止请求："+F(d,"cancelled")+" 项。");Status(false);});}
    void Remove(){if(state=="holding"||state=="quota unavailable"||state=="stale wait"){Toast("请先停止正在等待的任务，再移除接入。");return;}
        if(Ask(kind=="adopted"?"停止由图形版管理此项目？旧版接入文件和信任保持原样。":"移除这个项目的守候？\n"+root+"\n只移除本工具创建且未被修改的两份文件。不会更改 Codex 的全局权限。"))
            Act("detach",reserve,mode,d=>{Apply(d,true);try{if(File.Exists(recent)&&File.ReadAllText(recent)==root)File.Delete(recent);}catch{}Toast(kind=="adoptable"?"已恢复旧版模式，原配置未改动。":"已移除项目接入。原任务、文件和其他工具不受影响。");});}
    static readonly Dictionary<string,string> Events=new Dictionary<string,string>{
        {"holding","开始等待"},{"sample","等待中 · 额度采样"},{"expired_reading","额度源仍返回旧窗口，将重读"},
        {"provider_unavailable","额度暂时读不到"},{"provider_recovered","已能重新读取额度"},{"released","额度已恢复，放行"},
        {"cancelled","已取消"},{"timed_out","等待超时"},{"stopped_unavailable","停止：连续读不到额度"}
    };
    static string Pc(object v){return v==null?"—":Convert.ToDouble(v).ToString("0.#")+"%";}
    void Timeline(){
        var r=root;int guard=epoch;if(r=="")return;
        Work(()=>Program.Call("timeline",r,8,"all"),d=>{if(guard==epoch)ShowTimeline(d);},Toast);
    }
    void ShowTimeline(Dictionary<string,object> data){
        var dlg=new Window{Title="守候记录",Owner=win,Width=660,Height=450,MinWidth=440,MinHeight=270,
            WindowStartupLocation=WindowStartupLocation.CenterOwner,FontFamily=win.FontFamily,FontSize=14};
        var shell=new DockPanel{Margin=new Thickness(16)};dlg.Content=shell;
        var caption=new TextBlock{Text="此项目 · 最近 7 天。仅记录守候事件和账户额度，不读取对话、命令或 Codex 网络连接。",TextWrapping=TextWrapping.Wrap,Margin=new Thickness(0,0,0,10)};
        DockPanel.SetDock(caption,Dock.Top);shell.Children.Add(caption);
        var foot=new DockPanel{Margin=new Thickness(0,10,0,0)};DockPanel.SetDock(foot,Dock.Bottom);shell.Children.Add(foot);
        var save=new Button{Content="导出匿名记录…",Padding=new Thickness(10,5,10,5)};
        var note=new TextBlock{VerticalAlignment=VerticalAlignment.Center,Margin=new Thickness(10,0,0,0)};
        foot.Children.Add(save);foot.Children.Add(note);
        var lines=new List<string>();
        foreach(var item in (System.Collections.IEnumerable)data["events"]){
            var x=(Dictionary<string,object>)item;string label;
            if(!Events.TryGetValue(F(x,"event"),out label))continue;
            string at=DateTimeOffset.FromUnixTimeSeconds(Convert.ToInt64(x["at"])).LocalDateTime.ToString("MM-dd HH:mm:ss");
            lines.Add(at+"   "+label+"   ·   轮次 "+F(x,"turn")+" / "+(F(x,"stage")=="tool"?"执行工具前":"提交前")+" #"+F(x,"call")+
                (x["five"]!=null?"   ·   五小时 "+Pc(x["five"])+" / 每周 "+Pc(x["week"]):""));
        }
        lines.Reverse();var list=new ListBox{ItemsSource=lines,BorderThickness=new Thickness(0)};
        if(lines.Count==0){list.ItemsSource=new[]{"还没有等待记录。下次触发守候时，这里会显示时间和额度。"};save.IsEnabled=false;}
        shell.Children.Add(list);
        save.Click+=(s,e)=>{var pick=new Microsoft.Win32.SaveFileDialog{FileName="quota-sleep-diagnostics.json",DefaultExt=".json",Filter="JSON (*.json)|*.json"};
            if(pick.ShowDialog(dlg)!=true)return;
            try{WriteReport(pick.FileName,data);note.Text="已保存到你选择的位置。";}catch(IOException){note.Text="未保存，请换个位置。";}catch(UnauthorizedAccessException){note.Text="无权写入这个位置。";}
        };
        dlg.ShowDialog();
    }
    static void WriteReport(string path,Dictionary<string,object> data){
        File.WriteAllText(path,new JavaScriptSerializer().Serialize(data),new UTF8Encoding(false));
    }
    void Demo(){var b=Get<Button>("Demo");b.IsEnabled=false;Toast("演示：剩余 4%，本次任务先等待。（模拟值，不是你的账户额度）");var t=new DispatcherTimer{Interval=TimeSpan.FromSeconds(3)};t.Tick+=(s,e)=>{t.Stop();b.IsEnabled=true;Toast("演示：额度恢复，原任务继续。实际守候无需打开此面板。");};t.Start();}
    void Shot(string name){win.UpdateLayout();var bmp=new RenderTargetBitmap((int)win.ActualWidth,(int)win.ActualHeight,96,96,PixelFormats.Pbgra32);bmp.Render(win);
        var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(bmp));using(var s=File.Create(Path.Combine(Program.Cache,name+".png")))png.Save(s);}
    public void StartQA(){
        win.ContentRendered+=(s,e)=>{try{
            Shot("first-run");string rp=Path.Combine(Program.Cache,"新手 测试项目");Directory.CreateDirectory(rp);root=rp;Apply(Program.Call("snapshot",root,8,"all"),true);
            if(kind!="new")throw new Exception("first project state");Shot("setup");
            Apply(Program.Call("attach",root,8,"all"),true);if(kind!="managed"||observed!=0)throw new Exception("trust state");Shot("configured");
            Apply(Program.Call("settings",root,12,"marked"),true);if(reserve!=12||mode!="marked")throw new Exception("settings");
            var bad=false;try{Program.Call("settings",root,77,"marked");}catch{bad=true;}if(!bad)throw new Exception("range");
            var report=Program.Call("timeline",root,8,"all");
            string output=Path.Combine(Program.Cache,"sample-report.json");WriteReport(output,report);
            var result=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(File.ReadAllText(output,Encoding.UTF8));
            if(Convert.ToInt32(result["schema"])!=1||!result.ContainsKey("events"))throw new Exception("report export");
            Apply(Program.Call("detach",root,8,"all"),true);if(kind!="new")throw new Exception("detach");
            File.WriteAllText(Path.Combine(Program.Cache,"qa-passed.txt"),"real executable rendered + isolated project service round trip; no trust/model/account call.");win.Close();
        }catch(Exception ex){File.WriteAllText(Path.Combine(Program.Cache,"qa-failed.txt"),ex.ToString());Application.Current.Shutdown(3);}};
    }
}
