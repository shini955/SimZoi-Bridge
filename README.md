## Description

**SimZoi Bridge** is a Windows tool that converts The Sims 4 animations into inZOI-compatible animations for the Velvet Animator Kit.

It automates skeletal retargeting and FBX export through Blender, allowing you to convert animations locally without AI services or manual bone mapping.

## Installation instructions

1. Download and extract the archive.
2. Keep all included files and folders together.
3. Install Blender 5.3.
4. Install `sims4_blender_addon` in Blender for `.package` and `.animation` support.
5. Obtain the Velvet Animator Kit separately.
6. Launch `SimZoi Bridge.exe`.
7. Click **Setup** and select your Blender executable and Velvet Animator Kit folder.

The Sims 4 reference skeleton is included and selected automatically.

## How to use

### Convert a single animation

1. Click **Browse** beside the source field.
2. Select a `.package`, `.animation`, or `.blend` file.
3. For `.package` files, select the desired CLIP from the resource table.
4. Choose the **Female** or **Male** Velvet target rig.
5. Set the output FBX path.
6. Optionally enable **Save a .blend for inspection**.
7. Click **Convert** and wait for retargeting and verification to finish.

### Batch conversion

1. Open a `.package` containing multiple CLIPs.
2. Choose the target rig.
3. Set the output path.
4. Click **Convert all CLIPs**.

Each CLIP will be exported as a separate FBX file.

### Inspect the animation

Open the generated `.blend` file in Blender and play the animation to review the movement.

### Create your inZOI mod

Import the exported FBX files into **Velvet Pack Maker** separately to build your mod.

## Main features

- Automatic Sims 4 to Velvet skeletal retargeting.
- Female and male Velvet target rigs.
- Included Sims 4 humanoid reference skeleton.
- `.package`, `.animation`, and `.blend` support.
- S4PE-style resource browser.
- Batch conversion.
- FBX export.
- Optional `.blend` output.
- Automatic retargeting verification.
- Fully local processing without AI services.

## Requirements

- Windows
- Blender 5.3
- Velvet Animator Kit
- `sims4_blender_addon` for raw CLIP imports

## Shout outs

- **VelvetZoi** — Velvet Animator Kit and target rigs.
- **Blender Foundation** — Blender.
- **Electronic Arts / Maxis** — The Sims 4 and related assets.
- **Sims 4 modding community** — Animation tools and resources.
- **Anthropic Claude** and **OpenAI ChatGPT** — Development assistance.

## Known limitations

Retargeting is still being refined. Some animations may require manual adjustments for precise contact, positioning, and interactions.

The included Sims 4 reference skeleton is shared between target types. Male source animations may require additional validation.

Facial animation is currently not supported.
