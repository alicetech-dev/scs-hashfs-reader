<img src=".github/brand/header.svg" width="100%" alt="SCS HashFS Reader (pure Python) · a Blackrose Corporation product" />

# SCS HashFS Reader (pure Python)

Read the game archives (`.scs`, **HashFS v2**) of **American Truck Simulator / Euro Truck Simulator 2** (1.50+) and
extract their textures to PNG. It is **pure Python with no native dependencies**, including a **GDeflate decompressor**
(the GPU-friendly compression format from DirectStorage that the games now use for textures).

- `hashfs.py`: parses the header, the zlib-compressed entry and metadata tables, and path hashing (**CityHash64**
  with the archive salt, reimplemented). It can `ls` a directory, `find` (walk), `cat` a file or show `info`.
- `gdeflate.py`: a GDeflate decoder with 32 interleaved bit streams and deferred copies, working on 64 KiB tiles.
- `tex2png.py`: rebuilds packed `.tobj` textures (the mip 0, with rows aligned to 256 bytes) into a DDS and then a PNG.
  Supports BC1-BC7 and uncompressed RGBA/BGRA.
- `listtex.py`: lists every packed texture under a folder with its size and format.

```bash
python3 hashfs.py "<ATS>/base.scs" ls /
python3 listtex.py "<ATS>/base_vehicle.scs" /vehicle/truck
python3 tex2png.py "<ATS>/base.scs" /material/ui/academy/book/book1/illustration/backwheel.tobj out.png   # needs Pillow
```
Speed: a 4 MB, 16-tile texture takes under a second. This is meant for modding (skins and reference), not bulk extraction.

Based on the format work in [sk-zk/TruckLib](https://github.com/sk-zk/TruckLib) (HashFs) and
[sk-zk/GisDeflate](https://github.com/sk-zk/GisDeflate). No game files are included. Code comments are in Spanish.

---
<div align="center">

<img src=".github/brand/logo.svg" width="380" alt="Blackrose Corporation" />

**A Blackrose Corporation product** · founded and led by **Blackrose**, founder &amp; CEO · [github.com/alicetech-dev](https://github.com/alicetech-dev)<br>
<sub>Un producto de Blackrose Corporation · fundada y dirigida por Blackrose, fundadora y CEO</sub>

</div>
