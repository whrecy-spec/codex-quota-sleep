# Run the shipped, ordinary GUI (no arguments) against a new synthetic profile.
# This harness only clicks controls of its own process; NEVER opens Codex or grants trust.
param([ValidateSet('zh','en')][string]$Language='zh',[string]$PackagedExe='')
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$projectRoot=Split-Path -Parent $PSScriptRoot
$exe=if($PackagedExe){(Resolve-Path -LiteralPath $PackagedExe).Path}else{Join-Path $projectRoot 'QuotaSleep.exe'}
$cat=Get-Content (Join-Path $projectRoot 'desktop/strings.json') -Raw -Encoding UTF8|ConvertFrom-Json
function Label($key){return [string]$cat.$key.$Language}
$box=Join-Path (Join-Path $projectRoot 'build') ('QuotaSleep-UI-'+[guid]::NewGuid().ToString('N'))
$sample=Join-Path $box 'Sample project'
$app=Join-Path $box 'CodexQuotaSleep'
[IO.Directory]::CreateDirectory($app)|Out-Null
[IO.Directory]::CreateDirectory($sample)|Out-Null
[IO.File]::WriteAllText((Join-Path $app 'last-project.txt'),$sample)
[IO.File]::WriteAllText((Join-Path $app 'ui-language.txt'),$Language)
$pi=[Diagnostics.ProcessStartInfo]::new($exe)
$pi.UseShellExecute=$false
$pi.EnvironmentVariables['LOCALAPPDATA']=$box
$pi.EnvironmentVariables['CODEX_HOME']=Join-Path $box 'isolated-codex'
$pi.WindowStyle=[Diagnostics.ProcessWindowStyle]::Hidden
$pr=[Diagnostics.Process]::Start($pi)
$A=[System.Windows.Automation.AutomationElement]
$T=[System.Windows.Automation.TreeScope]
function Elements($el,$prop,$value){$c=[System.Windows.Automation.PropertyCondition]::new($prop,$value);return $el.FindAll($T::Descendants,$c)}
function Find-Id($name){foreach($candidate in (Elements $win $A::AutomationIdProperty $name)){return $candidate};return $null}
function Wait-For($fn,$label){$limit=[DateTime]::UtcNow.AddSeconds(22);do{try{$v=&$fn;if($v){return $v}}catch{};Start-Sleep -Milliseconds 150}while([DateTime]::UtcNow -lt $limit);throw "Timeout: $label"}
function Click($el){$el.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()}
Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class SyntheticDialogProbe {
 public delegate bool EnumProc(IntPtr h,IntPtr x);
 [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr h,EnumProc cb,IntPtr x);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern IntPtr SendMessageTimeout(IntPtr h,uint msg,IntPtr cap,StringBuilder text,uint flags,uint ms,out IntPtr result);
 [DllImport("user32.dll")] public static extern IntPtr GetDlgItem(IntPtr h,int id);
 [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h,uint msg,IntPtr w,IntPtr l);
 public static string ReadChildren(IntPtr h){
  StringBuilder combined=new StringBuilder();
  EnumChildWindows(h,delegate(IntPtr c,IntPtr x){var b=new StringBuilder(2048);IntPtr n;SendMessageTimeout(c,13,(IntPtr)b.Capacity,b,2,300,out n);combined.Append(b.ToString()).Append(" ");return true;},IntPtr.Zero);
  return combined.ToString();
 }
}
"@
function Confirm-OwnFixture{
 $dialog=Wait-For {foreach($e in (Elements $win $A::ClassNameProperty '#32770')){if($e.Current.ProcessId -eq $pr.Id){return $e}};return $null} 'fixture-only setup confirmation'
 $hwnd=[IntPtr]$dialog.Current.NativeWindowHandle
 $null=Wait-For {$txt=[SyntheticDialogProbe]::ReadChildren($hwnd);$txt.Contains($sample)} 'correct synthetic project path in confirmation'
 $button=[SyntheticDialogProbe]::GetDlgItem($hwnd,1)
 if($button -eq [IntPtr]::Zero){throw 'Missing fixture-only OK button'}
 $null=[SyntheticDialogProbe]::PostMessage($button,245,[IntPtr]::Zero,[IntPtr]::Zero)
}
try {
 $win=Wait-For {$pr.Refresh();if($pr.MainWindowHandle -ne 0){return $A::FromHandle($pr.MainWindowHandle)}} 'real program window'
 $next=Wait-For {$b=Find-Id 'Next';if($b -and $b.Current.Name -eq (Label 'action.enable')){return $b}} 'first onboarding action'
 Click $next
 Confirm-OwnFixture
 Wait-For {$h=Find-Id 'Headline';$h.Current.Name -eq (Label 'state.pending')} 'pending (NOT trusted) status' | Out-Null
 $cfg=Join-Path $sample '.codex\hooks.json'
 if(!(Test-Path -LiteralPath $cfg)){throw 'Missing synthetic project hook'}
 $old=(Get-FileHash -LiteralPath $cfg).Hash
 $val=(Find-Id 'Reserve').GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
 $val.SetValue('12');Click (Find-Id 'Save')
 Wait-For {(Find-Id 'Notice').Current.Name -like ((Label 'notice.saved')+'*')} 'settings saved' | Out-Null
 if((Get-FileHash -LiteralPath $cfg).Hash -ne $old){throw 'Settings unexpectedly changed trusted definition.'}
 # Seed synthetic wait history in this process's temp profile only.
 & python -B (Join-Path $PSScriptRoot 'seed_gui_fixture.py') $box $sample
 if($LASTEXITCODE -ne 0){throw 'could not create isolated history fixture'}
 Click (Find-Id 'History')
 $history=Wait-For {foreach($el in (Elements $win $A::NameProperty (Label 'history.title'))){if($el.Current.ControlType.ProgrammaticName -eq 'ControlType.Window'){return $el}};return $null} 'wait history window'
 $entry=Wait-For {foreach($el in (Elements $history $A::ControlTypeProperty ([System.Windows.Automation.ControlType]::ListItem))){if($el.Current.Name -like ('*'+(Label 'event.holding')+'*'+(Label 'history.five')+'4%*')){return $el}};return $null} 'history entry with synthetic percentage'
 $export=Wait-For {foreach($el in (Elements $history $A::NameProperty (Label 'history.export'))){return $el}} 'report export button'
 if(!$export.Current.IsEnabled){throw 'export not enabled for real records'}
 # The common Windows file picker belongs to the user. Do not display it during
 # unattended desktop checks. The same writer is exercised in isolated EXE QA.
 $history.GetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern).Close()
 # Cancel/uninstall own synthetic fixture, not any real project.
 (Find-Id 'More').GetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern).Expand()
 $review=Find-Id 'Review'
 if(!$review -or $review.Current.Name -ne (Label 'action.review')){throw 'Missing review action'}
 Click (Find-Id 'Demo')
 Wait-For {(Find-Id 'Notice').Current.Name -eq (Label 'demo.ready')} 'no-quota timer demo completed'|Out-Null
 Click (Find-Id 'Remove')
 Confirm-OwnFixture
 Wait-For {!(Test-Path -LiteralPath $cfg)} 'remove synthetic config'|Out-Null
 Write-Output 'GUI JOURNEY PASS: ordinary EXE -> project setup -> confirmation -> honest pending state -> change threshold without hook rewrite -> inspect wait history -> confirm report export is enabled -> remove. No account/model/trust action.'
} finally {
 if(!$pr.HasExited){$null=$pr.CloseMainWindow();if(!$pr.WaitForExit(2500)){$pr.Kill()}}
}
