using System;
using System.IO;
using System.IO.Compression;
using System.Collections.Generic;
using System.Text;

static class ClipNames {
    public class Row {
        public string Name, Tag, Type, Group, Instance;
        public int Index;
    }
    class Entry {
        public long Offset;
        public int Size;
        public uint Type, Group, InstanceHigh, InstanceLow;
        public ushort Compression;
    }
    static string Name(byte[] data) {
        byte[] magic = Encoding.ASCII.GetBytes("_pilC3S_");
        for(int i=0;i+48<=data.Length;i++) {
            if(data[i]!=magic[0]) continue;
            int j=0; while(j<magic.Length && data[i+j]==magic[j]) j++;
            if(j!=magic.Length) continue;
            uint version=BitConverter.ToUInt32(data,i+8);
            if(version!=2) return null;
            uint offset=BitConverter.ToUInt32(data,i+40);
            if(offset==0 || offset>=data.Length-i) return null;
            int start=i+(int)offset, end=start;
            while(end<data.Length && end-start<1024 && data[end]!=0) end++;
            if(end==start || end-start>=1024) return null;
            return Encoding.ASCII.GetString(data,start,end-start).Trim();
        }
        return null;
    }
    static byte[] ReadResource(FileStream f, Entry e) {
        if(e.Size<0 || e.Size>128*1024*1024) return null;
        f.Position=e.Offset;
        byte[] data=new byte[e.Size]; int n=0;
        while(n<data.Length) { int k=f.Read(data,n,data.Length-n); if(k==0) return null; n+=k; }
        if(e.Compression==0) return data;
        if(e.Compression!=0x5a42 || data.Length<6) return null;
        using(var input=new MemoryStream(data,2,data.Length-6))
        using(var zip=new DeflateStream(input,CompressionMode.Decompress))
        using(var output=new MemoryStream()) {
            byte[] buf=new byte[8192]; int got;
            while((got=zip.Read(buf,0,buf.Length))>0) {
                if(output.Length+got>128*1024*1024) return null;
                output.Write(buf,0,got);
            }
            return output.ToArray();
        }
    }
    static Dictionary<ulong,string> ReadNameMap(byte[] data) {
        var names=new Dictionary<ulong,string>();
        using(var stream=new MemoryStream(data)) using(var r=new BinaryReader(stream,Encoding.UTF8)) {
            uint version=r.ReadUInt32(), count=r.ReadUInt32();
            if(version!=1 || count>1000000) return names;
            for(uint i=0;i<count;i++) {
                ulong id=r.ReadUInt64(); int length=r.ReadInt32();
                if(length<0 || length>65536) throw new InvalidDataException("Invalid NameMap.");
                char[] chars=r.ReadChars(length);
                if(chars.Length!=length) throw new EndOfStreamException();
                names[id]=new string(chars);
            }
        }
        return names;
    }
    public static List<Row> Package(string path) {
        var entries=new List<Entry>();
        using(var f=File.OpenRead(path)) using(var r=new BinaryReader(f)) {
            if(r.ReadUInt32()!=0x46504244 || r.ReadUInt32()!=2) throw new Exception("Expected a DBPF version 2 package.");
            f.Position=36; uint count=r.ReadUInt32(), shortOffset=r.ReadUInt32(); r.ReadUInt32();
            long offset=shortOffset;
            if(offset==0) { f.Position=64; offset=checked((long)r.ReadUInt64()); }
            f.Position=offset; uint flags=r.ReadUInt32();
            if((flags & ~7u)!=0) throw new Exception("Unsupported package index.");
            uint ct=0,cg=0,ch=0;
            if((flags&1)!=0) ct=r.ReadUInt32();
            if((flags&2)!=0) cg=r.ReadUInt32();
            if((flags&4)!=0) ch=r.ReadUInt32();
            for(uint i=0;i<count;i++) {
                uint type=(flags&1)!=0?ct:r.ReadUInt32();
                uint group=(flags&2)!=0?cg:r.ReadUInt32();
                uint high=(flags&4)!=0?ch:r.ReadUInt32();
                uint low=r.ReadUInt32(), start=r.ReadUInt32(), packed=r.ReadUInt32(); r.ReadUInt32();
                ushort compression=0;
                if((packed&0x80000000)!=0) { compression=r.ReadUInt16(); r.ReadUInt16(); }
                if((type==0x6B20C4F3 || type==0x0166038C) && compression!=0xffe0)
                    entries.Add(new Entry { Offset=start, Size=(int)(packed&0x7fffffff),
                        Type=type, Group=group, InstanceHigh=high, InstanceLow=low, Compression=compression });
            }
            var names=new Dictionary<ulong,string>();
            foreach(var e in entries) {
                if(e.Type!=0x0166038C || e.Group!=0 || e.InstanceHigh!=0 || e.InstanceLow!=0) continue;
                try { byte[] data=ReadResource(f,e); if(data!=null) names=ReadNameMap(data); }
                catch(InvalidDataException) {} catch(EndOfStreamException) {}
                break;
            }
            var rows=new List<Row>();
            foreach(var e in entries) {
                if(e.Type!=0x6B20C4F3) continue;
                ulong id=((ulong)e.InstanceHigh<<32)|e.InstanceLow;
                string name; if(!names.TryGetValue(id,out name)) name="";
                rows.Add(new Row { Name=name, Tag="CLIP", Type="0x"+e.Type.ToString("X8"),
                    Group="0x"+e.Group.ToString("X8"), Instance="0x"+id.ToString("X16"), Index=rows.Count });
            }
            return rows;
        }
    }
    public static string Animation(string path) {
        if(new FileInfo(path).Length>128*1024*1024) return null;
        return Name(File.ReadAllBytes(path));
    }
}
