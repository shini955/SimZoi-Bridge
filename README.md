# SimZoi Bridge

SimZoi Bridge is a Windows application that retargets The Sims 4 skeletal animations to Velvet rigs and exports FBX files through Blender. Processing runs locally without AI services.

## Features

- Read `.package`, `.animation` and compatible `.blend` inputs.
- Browse and sort CLIP resources by name, type, group and instance.
- Retarget to female or male Velvet rigs.
- Convert individual clips or all CLIPs in a package.
- Export FBX and optionally save a Blender file for inspection.
- Verify the evaluated rig against the calculated targets.

## Requirements

- Windows and Blender 5.3.
- Velvet Animator Kit, obtained separately.
- `sims4_blender_addon` in Blender for raw CLIP imports.
- A compatible Sims 4 rig .blend for raw inputs. The packaged application includes a reference rig when redistribution is permitted. Third-party assets are excluded from this source repository.

## Build

The Windows interface uses the .NET Framework C# compiler included with many Windows installations.

From PowerShell, run:

```powershell
.\build.ps1
```

This creates `SimZoi Bridge.exe` beside the source files. Keep the Python files next to the executable.

## Configure and run

1. Open `SimZoi Bridge.exe`.
2. Click **Setup** and select your Blender executable and Velvet Animator Kit folder.
3. For raw CLIPs, select a compatible Sims 4 rig .blend if the bundled reference is unavailable.
4. Browse to an input, select a CLIP and target rig, then choose an FBX output path.
5. Click **Convert**, or **Convert all CLIPs** for a package.

The exported FBX can be imported into Velvet Pack Maker separately.

## Project layout

- `Janela.cs` — Windows interface and Blender process launcher.
- `ClipNames.cs` — package resource table and NameMap reader.
- `dbpf.py` — package resource extraction.
- `retarget.py` — Blender import, conversion and export entry point.
- `solver.py` — FK control retargeting and verification.
- `build.ps1` — Windows interface build script.

## Limitations

The included workflow uses a shared Sims 4 humanoid reference. Original male source clips require further validation. Contact and floor placement may need manual adjustments. Facial animation is not retargeted.

## Credits

VelvetZoi for the Velvet Animator Kit, Blender Foundation for Blender, and the Sims 4 modding community for animation tools. The Sims 4 and related assets belong to Electronic Arts / Maxis. Development assistance from Anthropic Claude and OpenAI ChatGPT.

## License

No license has been selected for this source code yet. Third-party software and assets retain their own terms.
