using System;
using System.IO;
using System.Reflection;
// 사용법: launch.exe <앱.exe> <모드> <출력폴더> [인자]
static class Launch
{
	[STAThread]
	static int Main(string[] a)
	{
		string dir = Path.GetFullPath(a[2]); Directory.CreateDirectory(dir); string data = Path.Combine(dir, "data"); Directory.CreateDirectory(data);
		Environment.SetEnvironmentVariable("OT_DIR", data); try { Console.OutputEncoding = new System.Text.UTF8Encoding(false); } catch { }
		Assembly asm = Assembly.LoadFrom(Path.GetFullPath(a[0])); Type t = asm.GetType("WinBench");
		string names = Path.GetFullPath(a[0]) + ".prof.txt"; if (File.Exists(names)) { Type p = asm.GetType("Prof"); p.GetField("Names").SetValue(null, File.ReadAllLines(names)); p.GetField("On").SetValue(null, true); }
		t.GetMethod("Run").Invoke(null, new object[] { a[1], dir, a.Length > 3 ? a[3] : "" }); return 0;
	}
}
