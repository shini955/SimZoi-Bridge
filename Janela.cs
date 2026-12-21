using System;
using System.IO;
using System.Diagnostics;
using System.Collections;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;
using System.Web.Script.Serialization;

class Bridge : Form {
    readonly string root=AppDomain.CurrentDomain.BaseDirectory;
    readonly TextBox source=new TextBox(), output=new TextBox(), log=new TextBox();
    readonly ListView list=new ListView();
    readonly ComboBox sex=new ComboBox();
    readonly CheckBox save=new CheckBox();
    readonly Button convert=new Button(), all=new Button(), settings=new Button(), browse=new Button();
    string blender="", kit="", template="";
    int version, sortColumn=-1;
    bool ascending=true, busy=false;
    Queue<int> pending=new Queue<int>();
    bool batch;
    string SettingsFile { get { return Path.Combine(root,"settings.json"); } }

    public Bridge() {
        Text="SimZoi Bridge"; ClientSize=new Size(900,620);
        StartPosition=FormStartPosition.CenterScreen;
        LabelAt("Source (.package, .animation or .blend)",16,12);
        source.SetBounds(16,34,752,25); Controls.Add(source);
        browse.Text="Browse…"; browse.SetBounds(780,32,104,28); Controls.Add(browse);
        browse.Click+=delegate { using(var d=new OpenFileDialog()) {
            d.Filter="Animation files|*.package;*.animation;*.blend|All files|*.*";
            if(d.ShowDialog()==DialogResult.OK) {
                source.Text=d.FileName;
                output.Text=Path.Combine(Path.GetDirectoryName(d.FileName),Path.GetFileNameWithoutExtension(d.FileName)+"_Velvet.fbx");
                LoadClips();
            }
        }};
        LabelAt("CLIP resources",16,70);
        list.SetBounds(16,92,868,220); list.View=View.Details; list.FullRowSelect=true;
        list.MultiSelect=false; list.HideSelection=false; Controls.Add(list);
        list.Columns.Add("Name",340); list.Columns.Add("Tag",65); list.Columns.Add("Type",105);
        list.Columns.Add("Group",105); list.Columns.Add("Instance",150);
        list.ColumnClick+=delegate(object s,ColumnClickEventArgs e) {
            ascending=sortColumn==e.Column ? !ascending : true; sortColumn=e.Column;
            list.ListViewItemSorter=new SortRows(sortColumn,ascending); list.Sort();
        };
        LabelAt("Target rig",16,323);
        sex.SetBounds(16,345,210,25); sex.DropDownStyle=ComboBoxStyle.DropDownList;
        sex.Items.AddRange(new object[]{"Female","Male"}); sex.SelectedIndex=0; Controls.Add(sex);
        LabelAt("Output FBX",16,382);
        output.SetBounds(16,404,752,25); Controls.Add(output);
        var outBrowse=new Button(); outBrowse.Text="Browse…"; outBrowse.SetBounds(780,402,104,28); Controls.Add(outBrowse);
        outBrowse.Click+=delegate { using(var d=new SaveFileDialog()) {
            d.Filter="FBX|*.fbx"; d.DefaultExt="fbx"; if(d.ShowDialog()==DialogResult.OK) output.Text=d.FileName;
        }};
        save.Text="Save a .blend for inspection"; save.SetBounds(16,440,400,25); Controls.Add(save);
        convert.Text="Convert"; convert.SetBounds(16,475,120,32); Controls.Add(convert);
        all.Text="Convert all CLIPs"; all.SetBounds(148,475,155,32); Controls.Add(all);
        settings.Text="Setup…"; settings.SetBounds(315,475,120,32); Controls.Add(settings);
        convert.Click+=delegate { batch=false; StartConversion(); };
        all.Click+=delegate {
            if(Path.GetExtension(source.Text).ToLowerInvariant()!=".package" || list.Items.Count==0) {
                MessageBox.Show("Select a package containing CLIPs first."); return;
            }
            pending.Clear(); for(int i=0;i<list.Items.Count;i++) pending.Enqueue(i);
            batch=true; StartConversion();
        };
        settings.Click+=delegate { using(var w=new Setup(blender,kit,template)) {
            if(w.ShowDialog(this)==DialogResult.OK) {
                blender=w.Blender; kit=w.Kit; template=w.Template; SaveSettings();
            }
        }};
        log.Multiline=true; log.ReadOnly=true; log.ScrollBars=ScrollBars.Vertical;
        log.SetBounds(16,518,868,86); Controls.Add(log);
        LoadSettings();
    }
    void LabelAt(string text,int x,int y) { var l=new Label(); l.Text=text; l.SetBounds(x,y,600,20); Controls.Add(l); }
    void Write(string s) { log.AppendText(s+Environment.NewLine); }
    void LoadSettings() {
        template=Path.Combine(root,"rigs","Sims4_Humanoid_Reference.blend");
        string standard=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
                                    @"Blender Foundation\Blender 5.3\blender.exe");
        if(File.Exists(standard)) blender=standard;
        if(!File.Exists(SettingsFile)) return;
        try {
            var data=new JavaScriptSerializer().Deserialize<Dictionary<string,string>>(File.ReadAllText(SettingsFile));
            if(data.ContainsKey("blender")) blender=data["blender"];
            if(data.ContainsKey("kit")) kit=data["kit"];
            if(data.ContainsKey("template") && File.Exists(data["template"])) template=data["template"];
        } catch(Exception) { Write("Could not read settings.json. Open Setup to configure paths."); }
    }
    void SaveSettings() {
        try {
            File.WriteAllText(SettingsFile,new JavaScriptSerializer().Serialize(
                new Dictionary<string,string>{{"blender",blender},{"kit",kit},{"template",template}}));
        } catch(Exception) { Write("Settings could not be saved. Paths will be used for this session."); }
    }
    void EnabledForWork(bool enabled) {
        busy=!enabled; convert.Enabled=all.Enabled=settings.Enabled=browse.Enabled=enabled;
        source.Enabled=output.Enabled=sex.Enabled=save.Enabled=list.Enabled=enabled;
    }
    void LoadClips() {
        list.Items.Clear(); list.ListViewItemSorter=null; sortColumn=-1;
        string path=source.Text; string ext=Path.GetExtension(path).ToLowerInvariant(); int v=++version;
        EnabledForWork(false); Write("Reading resources…");
        System.Threading.ThreadPool.QueueUserWorkItem(delegate {
            var rows=new List<ClipNames.Row>(); string error=null;
            try {
                if(ext==".package") rows=ClipNames.Package(path);
                else rows.Add(new ClipNames.Row { Name=Path.GetFileName(path), Tag=ext==".animation"?"CLIP":"BLEND",
                    Type="",Group="",Instance="",Index=0 });
            } catch(Exception e) { error=e.Message; }
            if(IsDisposed) return;
            BeginInvoke((Action)delegate {
                if(v!=version) return;
                foreach(var row in rows) {
                    var item=new ListViewItem(row.Name ?? ""); item.Tag=row.Index;
                    item.SubItems.Add(row.Tag ?? ""); item.SubItems.Add(row.Type ?? "");
                    item.SubItems.Add(row.Group ?? ""); item.SubItems.Add(row.Instance ?? ""); list.Items.Add(item);
                }
                if(list.Items.Count>0) list.Items[0].Selected=true;
                EnabledForWork(true);
                if(error!=null) Write("Error: "+error); else Write(rows.Count+" CLIP(s) found.");
            });
        });
    }
    void StartConversion() {
        try {
            if(!File.Exists(source.Text)||list.SelectedItems.Count==0) throw new Exception("Select a source CLIP first.");
            if(!File.Exists(blender)) throw new Exception("Open Setup and select blender.exe.");
            if(!File.Exists(Path.Combine(kit,"velvet_animator.zip")) ||
               !File.Exists(Path.Combine(kit,"rigs","VelvetRig_F.blend")) ||
               !File.Exists(Path.Combine(kit,"rigs","VelvetRig_M.blend")))
                throw new Exception("Open Setup and select the Velvet Animator Kit folder.");
            bool raw=Path.GetExtension(source.Text).ToLowerInvariant()!=".blend";
            if(raw && !File.Exists(template)) throw new Exception("Restore the bundled Sims 4 rig or select a compatible rig in Setup.");
            string dest=Path.GetFullPath(output.Text);
            if(Path.GetExtension(dest).ToLowerInvariant()!=".fbx") throw new Exception("Choose an .fbx output path.");
            int index=batch ? pending.Dequeue() : (int)list.SelectedItems[0].Tag;
            if(batch) dest=Path.Combine(Path.GetDirectoryName(dest),Path.GetFileNameWithoutExtension(dest)+"_"+index.ToString("D3")+".fbx");
            if(File.Exists(dest)||(save.Checked && File.Exists(Path.ChangeExtension(dest,".blend"))))
                throw new Exception("Output already exists. Choose a different name.");
            string job=Path.GetTempFileName();
            var data=new Dictionary<string,object> {{"source",Path.GetFullPath(source.Text)},{"output",dest},
                {"template",template},{"clip_index",index},{"save_blend",save.Checked},{"fbx",true},
                {"kit_zip",Path.Combine(kit,"velvet_animator.zip")}};
            File.WriteAllText(job,new JavaScriptSerializer().Serialize(data));
            string rig=Path.Combine(kit,"rigs","VelvetRig_"+(sex.SelectedIndex==0?"F":"M")+".blend");
            var p=new Process(); p.StartInfo.FileName=blender;
            p.StartInfo.Arguments="-b -Y \""+rig+"\" --python-exit-code 1 --python \""+Path.Combine(root,"retarget.py")+"\" -- \""+job+"\"";
            p.StartInfo.UseShellExecute=false; p.StartInfo.CreateNoWindow=true;
            p.StartInfo.RedirectStandardOutput=true; p.StartInfo.RedirectStandardError=true; p.EnableRaisingEvents=true;
            p.OutputDataReceived+=delegate(object s,DataReceivedEventArgs e) { if(e.Data!=null && !IsDisposed) BeginInvoke((Action)delegate { Write(e.Data); }); };
            p.ErrorDataReceived+=delegate(object s,DataReceivedEventArgs e) { if(e.Data!=null && !IsDisposed) BeginInvoke((Action)delegate { Write(e.Data); }); };
            p.Exited+=delegate {
                try { File.Delete(job); } catch(Exception) {}
                if(IsDisposed) return;
                BeginInvoke((Action)delegate {
                    if(p.ExitCode==0 && batch && pending.Count>0) { StartConversion(); return; }
                    batch=false; EnabledForWork(true); Write(p.ExitCode==0?"Conversion complete.":"Conversion failed.");
                });
            };
            if(!busy) log.Clear();
            EnabledForWork(false); Write("Converting CLIP "+index+" to "+dest);
            p.Start(); p.BeginOutputReadLine(); p.BeginErrorReadLine();
        } catch(Exception e) { batch=false; EnabledForWork(true); MessageBox.Show(e.Message); }
    }
    [STAThread] static void Main() { Application.EnableVisualStyles(); Application.Run(new Bridge()); }
}

class SortRows : IComparer {
    int column; bool asc;
    public SortRows(int c,bool a) { column=c; asc=a; }
    public int Compare(object x,object y) {
        var a=(ListViewItem)x; var b=(ListViewItem)y;
        int n=StringComparer.OrdinalIgnoreCase.Compare(a.SubItems[column].Text,b.SubItems[column].Text);
        if(n==0) n=((int)a.Tag).CompareTo((int)b.Tag);
        return asc?n:-n;
    }
}

class Setup : Form {
    TextBox blender=new TextBox(), kit=new TextBox(), template=new TextBox();
    public string Blender { get { return blender.Text.Trim(); } }
    public string Kit { get { return kit.Text.Trim(); } }
    public string Template { get { return template.Text.Trim(); } }
    public Setup(string b,string k,string t) {
        Text="SimZoi Bridge Setup"; ClientSize=new Size(680,235); StartPosition=FormStartPosition.CenterParent;
        Row("Blender executable",blender,b,15,false);
        Row("Velvet Animator Kit folder",kit,k,72,true);
        Row("Sims 4 rig .blend (optional override)",template,t,129,false);
        var ok=new Button(); ok.Text="Save"; ok.SetBounds(555,191,105,29); ok.DialogResult=DialogResult.OK;
        Controls.Add(ok); AcceptButton=ok;
    }
    void Row(string label,TextBox box,string value,int y,bool folder) {
        var l=new Label(); l.Text=label; l.SetBounds(16,y,640,20); Controls.Add(l);
        box.Text=value; box.SetBounds(16,y+21,525,24); Controls.Add(box);
        var b=new Button(); b.Text="Browse…"; b.SetBounds(555,y+19,105,27); Controls.Add(b);
        b.Click+=delegate {
            if(folder) using(var d=new FolderBrowserDialog()) { if(d.ShowDialog()==DialogResult.OK) box.Text=d.SelectedPath; }
            else using(var d=new OpenFileDialog()) {
                d.Filter=box==blender?"Blender executable|blender.exe|Executables|*.exe":"Blender file|*.blend";
                if(d.ShowDialog()==DialogResult.OK) box.Text=d.FileName;
            }
        };
    }
}
