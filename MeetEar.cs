// MeetEar：同時開兩個會議時，分開調每個會議的音量
//
// 點右下角的喇叭圖示 → 音量面板：每個正在出聲的程式一條拉桿。
// 兩個會議都在 Chrome 時：按「開第二個 Chrome」另外開一個獨立的 Chrome（自己的資料夾），
// Windows 會把它當成另一個程式，就有自己的一條拉桿。
//
// 原理：Windows Core Audio 每個程式有自己的 audio session（ISimpleAudioVolume），
// 同一個 Chrome 的所有分頁共用一個，所以要另外開一個 Chrome 才分得開。
//
// 編譯：build.bat（用 Windows 內建的 .NET Framework 4 編譯器，不用另外安裝）

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Management;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace MeetEar
{
    static class Program
    {
        public const string Title = "MeetEar 會議音量";

        [STAThread]
        static void Main()
        {
            bool created;
            using (var mutex = new Mutex(true, "MeetEar_SingleInstance_jesselin0420", out created))
            {
                if (!created)
                {
                    MessageBox.Show("MeetEar 已經在執行了（右下角的喇叭圖示）。", Title);
                    return;
                }
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Application.Run(new App());
            }
        }
    }

    // ───────────────────────── 每個程式的聲音 ─────────────────────────

    // 一個程式（可能有好幾個 session：好幾個音效裝置、或一個程式開好幾路聲音）
    class AppAudio
    {
        public string Key;    // 執行檔名稱（小寫）；另開的瀏覽器後面加 "#2"
        public string Name;   // 顯示的名稱
        public bool Playing;  // 有沒有正在出聲的 session
        public readonly List<CoreAudio.ISimpleAudioVolume> Volumes = new List<CoreAudio.ISimpleAudioVolume>();

        // 0～100；好幾個 session 時用最大的
        public int Volume
        {
            get
            {
                float max = -1;
                foreach (var v in Volumes)
                {
                    try { float f; v.GetMasterVolume(out f); if (f > max) max = f; }
                    catch (COMException) { }
                }
                return max < 0 ? 0 : (int)Math.Round(max * 100);
            }
            set
            {
                Guid ctx = Guid.Empty;
                float f = Math.Max(0, Math.Min(100, value)) / 100f;
                foreach (var v in Volumes)
                {
                    try { v.SetMasterVolume(f, ref ctx); }
                    catch (COMException) { }   // session 剛好消失
                }
            }
        }
    }

    static class CoreAudio
    {
        static readonly int myPid = Process.GetCurrentProcess().Id;

        // 所有輸出裝置上的所有程式（不含系統音效、已結束的），照名稱排序；正在出聲的排前面
        public static List<AppAudio> ListApps()
        {
            var byKey = new Dictionary<string, AppAudio>();
            var enumerator = (IMMDeviceEnumerator)new MMDeviceEnumerator();
            IMMDeviceCollection devices;
            enumerator.EnumAudioEndpoints(0 /* eRender */, 1 /* DEVICE_STATE_ACTIVE */, out devices);
            uint count;
            devices.GetCount(out count);
            for (uint i = 0; i < count; i++)
            {
                try
                {
                    IMMDevice dev;
                    devices.Item(i, out dev);
                    Guid iid = typeof(IAudioSessionManager2).GUID;
                    object o;
                    dev.Activate(ref iid, 23 /* CLSCTX_ALL */, IntPtr.Zero, out o);
                    IAudioSessionEnumerator sessions;
                    ((IAudioSessionManager2)o).GetSessionEnumerator(out sessions);
                    int n;
                    sessions.GetCount(out n);
                    for (int j = 0; j < n; j++)
                    {
                        IAudioSessionControl2 s;
                        sessions.GetSession(j, out s);
                        if (s.IsSystemSoundsSession() == 0) continue;   // S_OK＝系統音效
                        int state;
                        s.GetState(out state);
                        if (state == 2 /* Expired */) continue;
                        uint pid;
                        s.GetProcessId(out pid);
                        if (pid == 0 || pid == myPid) continue;
                        var info = Procs.Get((int)pid);
                        if (info == null) continue;
                        AppAudio app;
                        if (!byKey.TryGetValue(info.Key, out app))
                            byKey[info.Key] = app = new AppAudio { Key = info.Key, Name = info.Name };
                        app.Playing |= state == 1;
                        app.Volumes.Add((ISimpleAudioVolume)s);
                    }
                }
                catch (COMException) { }   // 這個裝置剛好拔掉了
                catch (InvalidCastException) { }
            }
            var list = new List<AppAudio>(byKey.Values);
            list.Sort((a, b) => a.Playing != b.Playing ? (a.Playing ? -1 : 1)
                                                       : string.Compare(a.Name, b.Name, StringComparison.CurrentCultureIgnoreCase));
            return list;
        }

        // ── COM 介面（只宣告用得到的，順序要跟系統的一樣） ──
        [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
        class MMDeviceEnumerator { }

        [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IMMDeviceEnumerator
        {
            void EnumAudioEndpoints(int dataFlow, int stateMask, out IMMDeviceCollection devices);
        }

        [ComImport, Guid("0BD7A1BE-7A1A-44DB-8397-CC5392387B5E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IMMDeviceCollection
        {
            void GetCount(out uint count);
            void Item(uint index, out IMMDevice device);
        }

        [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IMMDevice
        {
            void Activate(ref Guid iid, int clsCtx, IntPtr activationParams, [MarshalAs(UnmanagedType.IUnknown)] out object iface);
        }

        [ComImport, Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IAudioSessionManager2
        {
            void GetAudioSessionControl(IntPtr sessionGuid, int flags, out IntPtr control);   // 沒用到，佔位
            void GetSimpleAudioVolume(IntPtr sessionGuid, int flags, out IntPtr volume);      // 沒用到，佔位
            void GetSessionEnumerator(out IAudioSessionEnumerator sessions);
        }

        [ComImport, Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IAudioSessionEnumerator
        {
            void GetCount(out int count);
            void GetSession(int index, out IAudioSessionControl2 session);
        }

        [ComImport, Guid("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IAudioSessionControl2
        {
            // IAudioSessionControl
            void GetState(out int state);
            void GetDisplayName(out IntPtr name);            // 以下沒用到的都是佔位
            void SetDisplayName(IntPtr name, IntPtr ctx);
            void GetIconPath(out IntPtr path);
            void SetIconPath(IntPtr path, IntPtr ctx);
            void GetGroupingParam(out Guid group);
            void SetGroupingParam(IntPtr group, IntPtr ctx);
            void RegisterAudioSessionNotification(IntPtr client);
            void UnregisterAudioSessionNotification(IntPtr client);
            // IAudioSessionControl2
            void GetSessionIdentifier(out IntPtr id);
            void GetSessionInstanceIdentifier(out IntPtr id);
            void GetProcessId(out uint pid);
            [PreserveSig] int IsSystemSoundsSession();
        }

        [ComImport, Guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        public interface ISimpleAudioVolume
        {
            void SetMasterVolume(float level, ref Guid eventContext);
            void GetMasterVolume(out float level);
        }
    }

    // ───────────────────────── 程式是誰 ─────────────────────────
    static class Procs
    {
        public static readonly string[] Browsers = { "chrome.exe", "msedge.exe" };

        public class Info
        {
            public string Key, Name;
            public DateTime Start;
        }

        static readonly Dictionary<int, Info> cache = new Dictionary<int, Info>();

        // 程式結束了回傳 null
        public static Info Get(int pid)
        {
            Process p;
            try { p = Process.GetProcessById(pid); }
            catch (ArgumentException) { return null; }
            using (p)
            {
                DateTime start = DateTime.MinValue;
                try { start = p.StartTime; } catch (Exception) { }   // 系統管理員權限的程式讀不到
                Info info;
                if (cache.TryGetValue(pid, out info) && info.Start == start) return info;

                string exe = p.ProcessName.ToLowerInvariant() + ".exe";
                string name = p.ProcessName;
                try
                {
                    string desc = p.MainModule.FileVersionInfo.FileDescription;
                    if (!string.IsNullOrEmpty(desc)) name = desc.Trim();
                }
                catch (Exception) { }
                string key = exe;
                if (Array.IndexOf(Browsers, exe) >= 0 && IsSecondBrowser(pid, exe))
                {
                    key = exe + "#2";
                    name += " 2（另開的）";
                }
                info = new Info { Key = key, Name = name, Start = start };
                if (cache.Count > 300) cache.Clear();
                cache[pid] = info;
                return info;
            }
        }

        // 出聲的是瀏覽器的子程式（音效服務）：往上找同名的上層程式，看命令列有沒有我們的資料夾
        static bool IsSecondBrowser(int pid, string exe)
        {
            string dir = SecondBrowser.DataDir(exe);
            int cur = pid;
            for (int i = 0; i < 10 && cur > 0; i++)
            {
                string name, cmd;
                int parent;
                if (!Query(cur, out name, out cmd, out parent)) return false;
                if (!string.Equals(name, exe, StringComparison.OrdinalIgnoreCase)) return false;
                if (cmd != null && cmd.IndexOf(dir, StringComparison.OrdinalIgnoreCase) >= 0) return true;
                cur = parent;
            }
            return false;
        }

        static bool Query(int pid, out string name, out string cmd, out int parent)
        {
            name = cmd = null;
            parent = 0;
            try
            {
                using (var s = new ManagementObjectSearcher(
                    "SELECT Name, CommandLine, ParentProcessId FROM Win32_Process WHERE ProcessId=" + pid))
                {
                    foreach (ManagementObject o in s.Get())
                    {
                        using (o)
                        {
                            name = o["Name"] as string;
                            cmd = o["CommandLine"] as string;
                            parent = Convert.ToInt32(o["ParentProcessId"]);
                            return true;
                        }
                    }
                }
            }
            catch (Exception) { }
            return false;
        }
    }

    // ───────────────────────── 第二個 Chrome ─────────────────────────
    static class SecondBrowser
    {
        public const string Url = "https://meet.google.com";

        public static string DataDir(string exe)
        {
            return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                "MeetEar", Path.GetFileNameWithoutExtension(exe) + "2");
        }

        public static string Find(string exe)
        {
            foreach (var hive in new[] { Registry.CurrentUser, Registry.LocalMachine })
            {
                using (var k = hive.OpenSubKey(@"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\" + exe))
                {
                    var v = k == null ? null : k.GetValue(null) as string;
                    if (v != null && File.Exists(v.Trim('"'))) return v.Trim('"');
                }
            }
            var guesses = exe == "chrome.exe"
                ? new[] { @"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
                          @"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
                          @"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" }
                : new[] { @"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
                          @"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" };
            foreach (var g in guesses)
            {
                var path = Environment.ExpandEnvironmentVariables(g);
                if (File.Exists(path)) return path;
            }
            return null;
        }

        // 回傳 null＝成功；firstTime：第一次開（要登入帳號）
        public static string Launch(string exe, out bool firstTime)
        {
            firstTime = false;
            string path = Find(exe);
            if (path == null) return "找不到 " + exe;
            string dir = DataDir(exe);
            firstTime = !Directory.Exists(dir);
            Directory.CreateDirectory(dir);
            try
            {
                Process.Start(new ProcessStartInfo(path,
                    "--user-data-dir=\"" + dir + "\" --no-first-run --no-default-browser-check --new-window " + Url)
                    { UseShellExecute = false });
            }
            catch (Exception e) { return "開不了 " + path + "：" + e.Message; }
            return null;
        }
    }

    // ───────────────────────── 音量面板 ─────────────────────────
    class MixerForm : Form
    {
        const int RowH = 52, W = 380;
        readonly Panel rowsPanel = new Panel { Location = new Point(0, 0) };
        readonly Label emptyLabel = new Label
        {
            AutoSize = false, TextAlign = ContentAlignment.MiddleCenter, ForeColor = Color.DimGray,
        };
        readonly Button chrome2Button = new Button { Text = "開第二個 Chrome（第二個會議用）" };
        readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer { Interval = 1000 };
        readonly List<Row> rows = new List<Row>();
        readonly HashSet<string> touched;   // 使用者調過的（結束時還原）
        const string EmptyText = "現在沒有程式在出聲。\n會議軟體要有聲音（進入會議）才會出現在這裡。";
        bool built;
        public int HiddenAt;   // 點工作列圖示時面板會先失去焦點關掉：剛關掉的不要馬上又打開

        public event EventHandler LaunchSecond;

        class Row
        {
            public AppAudio App;
            public Label Name, Pct;
            public TrackBar Bar;
            public bool Updating;
        }

        public MixerForm(HashSet<string> touched)
        {
            this.touched = touched;
            Text = Program.Title;
            Font = new Font("Microsoft JhengHei UI", 9.5f);
            FormBorderStyle = FormBorderStyle.FixedToolWindow;
            StartPosition = FormStartPosition.Manual;
            ShowInTaskbar = false;
            TopMost = true;
            KeyPreview = true;
            chrome2Button.Click += delegate { if (LaunchSecond != null) LaunchSecond(this, EventArgs.Empty); };
            Controls.Add(rowsPanel);
            Controls.Add(emptyLabel);
            Controls.Add(chrome2Button);
            timer.Tick += delegate { RefreshApps(); };
            Deactivate += delegate { HiddenAt = Environment.TickCount; Hide(); };
            KeyDown += (s, e) => { if (e.KeyCode == Keys.Escape) Hide(); };
            VisibleChanged += delegate { timer.Enabled = Visible; };
        }

        public void ShowNearTray()
        {
            RefreshApps();
            var wa = Screen.FromPoint(Cursor.Position).WorkingArea;
            Location = new Point(wa.Right - Width - 8, wa.Bottom - Height - 8);
            Show();
            Activate();
        }

        void RefreshApps()
        {
            List<AppAudio> apps;
            emptyLabel.Text = EmptyText;
            try { apps = CoreAudio.ListApps(); }
            catch (Exception e)
            {
                emptyLabel.Text = "讀不到音量：" + e.Message;
                apps = new List<AppAudio>();
            }
            bool same = built && apps.Count == rows.Count;
            for (int i = 0; same && i < apps.Count; i++) same = apps[i].Key == rows[i].App.Key;
            if (same)
            {
                for (int i = 0; i < apps.Count; i++)
                {
                    rows[i].App = apps[i];
                    if (!rows[i].Bar.Capture) SetBar(rows[i], apps[i].Volume);   // 正在拉的不要跳回去
                    rows[i].Name.ForeColor = apps[i].Playing ? SystemColors.ControlText : Color.Gray;
                }
                return;
            }
            Rebuild(apps);
        }

        void Rebuild(List<AppAudio> apps)
        {
            SuspendLayout();
            built = true;
            foreach (var r in rows) { r.Name.Dispose(); r.Bar.Dispose(); r.Pct.Dispose(); }
            rows.Clear();
            int y = 8;
            foreach (var app in apps)
            {
                var r = new Row { App = app };
                r.Name = new Label
                {
                    Text = app.Name, AutoEllipsis = true, Location = new Point(10, y + 4), Size = new Size(130, 22),
                    ForeColor = app.Playing ? SystemColors.ControlText : Color.Gray,
                };
                r.Bar = new TrackBar
                {
                    Minimum = 0, Maximum = 100, TickFrequency = 10, SmallChange = 5, LargeChange = 10,
                    Location = new Point(140, y), Size = new Size(180, RowH - 8),
                };
                r.Pct = new Label { Location = new Point(322, y + 4), Size = new Size(48, 22), TextAlign = ContentAlignment.MiddleRight };
                var row = r;
                r.Bar.ValueChanged += delegate
                {
                    row.Pct.Text = row.Bar.Value + "%";
                    if (row.Updating) return;
                    row.App.Volume = row.Bar.Value;
                    touched.Add(row.App.Key);
                };
                SetBar(r, app.Volume);
                rowsPanel.Controls.Add(r.Name);
                rowsPanel.Controls.Add(r.Bar);
                rowsPanel.Controls.Add(r.Pct);
                rows.Add(r);
                y += RowH;
            }
            int listH = Math.Max(y, 8);
            rowsPanel.Size = new Size(W, listH);
            emptyLabel.Visible = apps.Count == 0;
            emptyLabel.Bounds = new Rectangle(10, 8, W - 20, 60);
            int top = apps.Count == 0 ? 76 : listH + 4;
            chrome2Button.Bounds = new Rectangle(10, top, W - 20, 32);
            var oldBottom = Bottom;
            ClientSize = new Size(W, top + 32 + 10);
            if (Visible) Top = oldBottom - Height;   // 往上長，不要超出工作列
            ResumeLayout();
        }

        static void SetBar(Row r, int v)
        {
            r.Updating = true;
            r.Bar.Value = Math.Max(0, Math.Min(100, v));
            r.Pct.Text = r.Bar.Value + "%";
            r.Updating = false;
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (e.CloseReason == CloseReason.UserClosing) { e.Cancel = true; Hide(); return; }
            base.OnFormClosing(e);
        }
    }

    // ───────────────────────── 主程式（工作列圖示） ─────────────────────────
    class App : ApplicationContext
    {
        readonly NotifyIcon tray;
        readonly MixerForm mixer;
        readonly HashSet<string> touched = new HashSet<string>();

        public App()
        {
            mixer = new MixerForm(touched);
            mixer.LaunchSecond += delegate { LaunchSecond(); };
            var menu = new ContextMenuStrip();
            menu.Items.Add("音量面板", null, delegate { mixer.ShowNearTray(); });
            menu.Items.Add("開第二個 Chrome", null, delegate { LaunchSecond(); });
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("結束", null, delegate { Quit(); });
            tray = new NotifyIcon
            {
                Icon = MakeIcon(),
                Text = Program.Title,
                ContextMenuStrip = menu,
                Visible = true,
            };
            tray.MouseClick += (s, e) =>
            {
                if (e.Button != MouseButtons.Left) return;
                if (mixer.Visible) mixer.Hide();
                else if (unchecked(Environment.TickCount - mixer.HiddenAt) > 300) mixer.ShowNearTray();
            };
            tray.ShowBalloonTip(3000, Program.Title, "點右下角的喇叭圖示調整每個程式的音量", ToolTipIcon.Info);
        }

        void LaunchSecond()
        {
            bool first;
            string err = SecondBrowser.Launch("chrome.exe", out first);
            if (err != null)
                tray.ShowBalloonTip(5000, Program.Title, err, ToolTipIcon.Warning);
            else if (first)
                tray.ShowBalloonTip(10000, Program.Title,
                    "這是另一個獨立的 Chrome：第一次要登入 Google 帳號。\n建議換一個主題顏色，比較分得出來。\n" +
                    "第二個會議在這裡開，出聲後音量面板會多一條「Google Chrome 2」。", ToolTipIcon.Info);
        }

        void Quit()
        {
            // Windows 會記住每個程式的音量：調過的還原成 100%，免得下次開會還是很小聲
            try
            {
                foreach (var app in CoreAudio.ListApps())
                    if (touched.Contains(app.Key)) app.Volume = 100;
            }
            catch (Exception) { }
            tray.Visible = false;
            tray.Dispose();
            mixer.Dispose();
            ExitThread();
        }

        static Icon MakeIcon()
        {
            using (var bmp = new Bitmap(32, 32))
            {
                using (var g = Graphics.FromImage(bmp))
                {
                    g.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
                    g.FillEllipse(new SolidBrush(Color.FromArgb(40, 120, 200)), 1, 1, 30, 30);
                    g.FillRectangle(Brushes.White, 8, 12, 5, 8);   // 喇叭
                    g.FillPolygon(Brushes.White, new[] { new Point(13, 12), new Point(19, 7), new Point(19, 25), new Point(13, 20) });
                    using (var pen = new Pen(Color.White, 2))
                        g.DrawArc(pen, 17, 10, 8, 12, -60, 120);   // 聲波
                }
                return Icon.FromHandle(bmp.GetHicon());
            }
        }
    }
}
