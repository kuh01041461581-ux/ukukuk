using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;
// System.Drawing 호출 앞뒤에 Prof.Enter/Leave 를 끼워 넣어요: instr.exe in.exe out.exe
static class Instr
{
	static readonly HashSet<string> Skip = new HashSet<string> { "Color", "Point", "PointF", "Size", "SizeF", "Rectangle", "RectangleF", "Prof" };
	static void Main(string[] a)
	{
		bool sym = true; ModuleDefinition m = null;
		try { m = ModuleDefinition.ReadModule(a[0], new ReaderParameters { ReadSymbols = true, SymbolReaderProvider = new EmbeddedPortablePdbReaderProvider() }); } catch (Exception ex) { Console.WriteLine("심볼 없음: " + ex.Message); sym = false; m = ModuleDefinition.ReadModule(a[0]); }
		TypeDefinition prof = m.GetType("Prof"); MethodDefinition en = prof.Methods.First(x => x.Name == "Enter"), le = prof.Methods.First(x => x.Name == "Leave"); List<string> names = new List<string>();
		foreach (TypeDefinition t in All(m.Types))
		{
			if (t.Name == "Prof" || t.Name == "WinBench" || t.FullName.StartsWith("WinBench")) continue;
			foreach (MethodDefinition md in t.Methods)
			{
				if (!md.HasBody) continue; MethodBody b = md.Body; List<Instruction> list = b.Instructions.ToList(); bool any = false; string src = null; int line = 0;
				foreach (Instruction i in list)
				{
					if (sym) { SequencePoint sp = md.DebugInformation.GetSequencePoint(i); if (sp != null && !sp.IsHidden) { src = Path.GetFileName(sp.Document.Url.Replace('\\', '/')); line = sp.StartLine; } }
					if (i.OpCode != OpCodes.Call && i.OpCode != OpCodes.Callvirt && i.OpCode != OpCodes.Newobj) continue; MethodReference r = i.Operand as MethodReference; if (r == null) continue; TypeReference dt = r.DeclaringType;
					if (dt == null || !(dt.Namespace ?? "").StartsWith("System.Drawing") || Skip.Contains(dt.Name)) continue;
					if (i.Previous != null && (i.Previous.OpCode.OpCodeType == OpCodeType.Prefix)) continue; if (r.Name.StartsWith("get_") && dt.Name != "Graphics") continue;
					int id = names.Count; names.Add(dt.Name + "." + r.Name + "/" + r.Parameters.Count + "  @" + t.Name + "." + md.Name + (src != null ? " " + src + ":" + line : "")); ILProcessor il = b.GetILProcessor(); any = true;
					OpCode oc = i.OpCode; object op = i.Operand; Instruction call = oc == OpCodes.Newobj ? il.Create(OpCodes.Newobj, r) : il.Create(oc, r);
					i.OpCode = OpCodes.Ldc_I4; i.Operand = id; Instruction e = il.Create(OpCodes.Call, en); il.InsertAfter(i, e); il.InsertAfter(e, call); Instruction q = il.Create(OpCodes.Ldc_I4, id); il.InsertAfter(call, q); il.InsertAfter(q, il.Create(OpCodes.Call, le));
				}
				if (any) foreach (Instruction i in b.Instructions) Long(i);
			}
		}
		m.Write(a[1]); File.WriteAllLines(a[1] + ".prof.txt", names.ToArray()); Console.WriteLine("측정 지점 " + names.Count);
	}
	static IEnumerable<TypeDefinition> All(IEnumerable<TypeDefinition> ts) { foreach (TypeDefinition t in ts) { yield return t; foreach (TypeDefinition n in All(t.NestedTypes)) yield return n; } }
	static void Long(Instruction i)
	{
		switch (i.OpCode.Code)
		{
			case Code.Br_S: i.OpCode = OpCodes.Br; break; case Code.Brtrue_S: i.OpCode = OpCodes.Brtrue; break; case Code.Brfalse_S: i.OpCode = OpCodes.Brfalse; break; case Code.Beq_S: i.OpCode = OpCodes.Beq; break; case Code.Bne_Un_S: i.OpCode = OpCodes.Bne_Un; break;
			case Code.Bge_S: i.OpCode = OpCodes.Bge; break; case Code.Bge_Un_S: i.OpCode = OpCodes.Bge_Un; break; case Code.Bgt_S: i.OpCode = OpCodes.Bgt; break; case Code.Bgt_Un_S: i.OpCode = OpCodes.Bgt_Un; break; case Code.Ble_S: i.OpCode = OpCodes.Ble; break; case Code.Ble_Un_S: i.OpCode = OpCodes.Ble_Un; break;
			case Code.Blt_S: i.OpCode = OpCodes.Blt; break; case Code.Blt_Un_S: i.OpCode = OpCodes.Blt_Un; break; case Code.Leave_S: i.OpCode = OpCodes.Leave; break;
		}
	}
}
