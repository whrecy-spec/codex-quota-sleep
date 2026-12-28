"""Windows-first local control panel. Only explicit buttons can change a project."""
import queue
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from . import install as cfg
from .cli import demo,doctor
from .hooks import root_id
from .store import State,db_path


def launch():
    app=tk.Tk(); app.title('Quota Sleep · Codex 额度守候'); app.geometry('690x545')
    p=ttk.Frame(app,padding=20); p.pack(fill='both',expand=True)
    ttk.Label(p,text='额度守候  /  Quota Sleep',font=('Segoe UI',19,'bold')).pack(anchor='w')
    ttk.Label(p,text='只守护主动标记的任务。安装前建议先运行离线演示。').pack(anchor='w',pady=(4,14))
    root=tk.StringVar(); reserve=tk.IntVar(value=8); length=tk.IntVar(value=360)
    row=ttk.Frame(p); row.pack(fill='x')
    ttk.Entry(row,textvariable=root).pack(side='left',fill='x',expand=True)
    ttk.Button(row,text='选择项目…',command=lambda:choose()).pack(side='left',padx=(6,0))
    row=ttk.Frame(p); row.pack(fill='x',pady=10)
    for label,var,minimum,maximum in [('预留 %',reserve,1,30),('最多等几分钟',length,1,360)]:
        ttk.Label(row,text=label).pack(side='left'); ttk.Spinbox(row,from_=minimum,to=maximum,textvariable=var,width=5).pack(side='left',padx=5)
    btns=ttk.Frame(p); btns.pack(fill='x'); more=ttk.Frame(p); more.pack(fill='x',pady=(5,8))
    box=tk.Text(p,wrap='word',height=10,state='disabled'); box.pack(fill='both',expand=True)
    q=queue.Queue()
    def log(s):
        box.configure(state='normal'); box.insert('end',str(s)+'\n'); box.see('end'); box.configure(state='disabled')
    def choose():
        selected=filedialog.askdirectory(parent=app)
        if selected: root.set(selected)
    def chosen():
        if not root.get(): raise ValueError('请先选择测试项目。')
        return Path(root.get()).resolve(strict=True)
    def safely(fn):
        try: fn()
        except Exception as exc: log(str(exc))
    def background(fn):
        def run():
            try: fn()
            except Exception as exc: q.put(str(exc))
        threading.Thread(target=run,daemon=True).start()
    def check():
        while True:
            try: log(q.get_nowait())
            except queue.Empty: break
        app.after(200,check)
    def install():
        r=chosen()
        if messagebox.askyesno('仅为这个项目安装',str(r)+'\n将新建 .codex/hooks.json；已有配置不会覆盖。继续？'):
            log(cfg.install(r,reserve.get(),length.get()*60)); log('重开并信任这个项目；任务首行写 [quota-sleep]。')
    def remove():
        r=chosen()
        if messagebox.askyesno('卸载',str(r)+'\n只删除本工具安装且未被修改的 hook。'):
            cfg.uninstall(r); log('已卸载此项目的 hook。')
    def cancel():
        r=chosen()
        if messagebox.askyesno('请求终止等待',str(r)+'\n对该项目已登记的守候发出停止请求？'):
            n=State().cancel(root_id(r)) if db_path().exists() else 0
            log('已标记停止：'+str(n))
    for parent,title,fn in [(btns,'离线演示',lambda:background(lambda:demo(q.put))),(btns,'读取真实额度',lambda:background(lambda:q.put(doctor()))),(btns,'安装到项目',install),(btns,'卸载',remove),(more,'查看本项目状态',lambda:log(State().latest(root_id(chosen())) if db_path().exists() else '无记录')),(more,'取消本项目守候',cancel)]:
        ttk.Button(parent,text=title,command=lambda fn=fn:safely(fn)).pack(side='left',padx=(0,5))
    log('无全局服务，无模型轮询，不会自动批准权限。桌面端真实跨窗口续接尚待验证。')
    check(); app.mainloop()
