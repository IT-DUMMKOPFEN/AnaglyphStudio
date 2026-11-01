"""Texts for the Help and Info windows (HTML for QTextBrowser)."""
from .. import APP_NAME, APP_VERSION, PUBLISHER

HELP_BASICS = f"""
<h2>How do 3D images for red-cyan glasses work?</h2>
<p>An <b>anaglyph</b> contains two views of the same scene in a single picture – one for the left eye and
one for the right eye. The two views are shifted slightly sideways against each other, just like our eyes see
the world from two points about 6.5&nbsp;cm (2.5&nbsp;in) apart.</p>
<p>To make sure each eye only sees “its” picture, the views are tinted in complementary colors:</p>
<ul>
 <li>The <span class="red">left eye</span> looks through the <span class="red">red lens</span> and sees the red part.</li>
 <li>The <span class="cyan">right eye</span> looks through the <span class="cyan">cyan lens</span> (blue + green) and sees the cyan part.</li>
</ul>
<p>The brain merges the two slightly different pictures into a single spatial impression.
The larger the shift (the <b>offset</b> or <b>parallax</b>), the stronger the depth.</p>

<h3>Types of glasses</h3>
<table>
<tr><th>Glasses</th><th>Note</th></tr>
<tr><td>Red / Cyan</td><td>Today's standard. Best color reproduction – all color modes available.</td></tr>
<tr><td>Red / Blue</td><td>Older glasses. The picture is split in grayscale.</td></tr>
<tr><td>Red / Green</td><td>Classic glasses from comics and books. Also grayscale.</td></tr>
</table>
<p>Rule of thumb: <b>red always goes in front of the left eye.</b> If the glasses are worn the wrong way round,
the picture looks flat or the depth is inverted.</p>

<h3>Where does the depth come from?</h3>
<p><b>1. Real stereo recordings</b> – two photos or videos taken side by side at roughly eye distance (two cameras,
a 3D camera, or one camera moved on a tripod). Such material often comes as <i>side-by-side</i> (left | right) or
<i>over/under</i> (top | bottom). This gives the most realistic depth – the program only has to tint the two halves
and overlay them.</p>
<p><b>2. Conversion from regular 2D material</b> – here the second view is missing and has to be calculated:</p>
<ul>
 <li><b>Classic offset</b>: just like in Photoshop or GIMP. The image is duplicated, one copy is shown only in the red
 channel, the other only in the cyan channel, and they are shifted horizontally. The whole picture then floats as
 <i>one</i> plane behind or in front of the screen – nice, but without real depth layering.</li>
 <li><b>3D Smart</b> (built in, no download): a small neural network of only about 4&nbsp;MB that is part of the
 program. It learned its depth from 3D Deep (see below). Fast enough for videos – also on computers without a
 graphics card.</li>
 <li><b>3D Deep</b>: a neural network (Depth Anything V2) estimates how far away every pixel is – even hair,
 leaves and thin structures. This gives by far the most convincing depth from 2D material.</li>
 <li><b>3D Deep Fast</b>: an older, smaller network (MiDaS). Less detailed, but several times faster on computers
 without a suitable graphics card – a good choice for long videos.</li>
</ul>
<p>Both 3D Deep variants run completely offline on your computer. With all three depth methods the program
slightly grows the foreground at depth edges before the views are created. This keeps the edge of an object together with the object and moves the
unavoidable stretching into the (usually blurry) background, where it is hardly visible.</p>

<h3>How 3D Smart learned its depth</h3>
<p>3D Smart uses a small depth network developed for {APP_NAME} (about one million parameters, MobileNetV3
encoder). It was trained by <i>distillation</i>: the large Depth Anything V2 model (3D Deep) calculated the depth
of about 12,500 very different photos, and the small network learned to reproduce these depth maps – including
the typical depth relations of people, rooms, landscapes and objects. The result is built into the program,
so nothing has to be downloaded.</p>
<table>
<tr><th>Method</th><th>Agreement with 3D Deep</th><th>Size</th></tr>
<tr><td>3D Smart (1.4)</td><td>0.83</td><td>4 MB, built in</td></tr>
<tr><td>3D Deep Fast</td><td>0.72</td><td>66 MB download</td></tr>
<tr><td>3D Smart (1.3, classical cues only)</td><td>0.68</td><td>–</td></tr>
</table>
<p>Agreement measured with 9 very different test photos (landscape, night, portrait, macro, indoor, sports …)
on a scale where 1.0 means the same depth order as 3D Deep. On our hockey test picture 3D Smart reaches 0.95
(3D Deep Fast 0.96, previous 3D Smart 0.41). 3D Deep remains the most detailed method, especially for hair and fine
structures.</p>
<p>Should the network ever be missing, 3D Smart automatically falls back to classical depth cues (ground plane, sky,
focus, main subject, detail, haze) – you can then choose the type of <b>scene</b> to help it.</p>

<h3>3D formats</h3>
<p>The two calculated views can be saved in different ways:</p>
<table>
<tr><th>Format</th><th>For</th><th>Size</th></tr>
<tr><td>Anaglyph</td><td>Red-cyan (red-blue, red-green) glasses on any screen</td><td>as chosen</td></tr>
<tr><td>Side-by-side</td><td>VR headsets (Meta Quest, Apple Vision Pro, …), 3D video players</td><td>double width</td></tr>
<tr><td>Half side-by-side</td><td>3D TVs and projectors (3D mode “Side by Side”)</td><td>as chosen</td></tr>
<tr><td>Half over/under</td><td>3D TVs and projectors (3D mode “Top and Bottom”)</td><td>as chosen</td></tr>
</table>

<h3>The screen plane (convergence)</h3>
<p>Anything that is in the same place in both views appears exactly <b>on</b> the screen. Objects with crossed
parallax come <b>out of</b> the screen, objects with uncrossed parallax lie <b>behind</b> it. It is usually most
comfortable when the picture sits slightly behind the screen and only a little pops out – especially at the edges,
otherwise the frame “cuts off” the object (window violation).</p>

<h3>The manual method (e.g. in Photoshop)</h3>
<ol>
 <li>Take two photos at eye distance (a tripod helps) and name them “left” and “right”.</li>
 <li>Crop both images to exactly the same size and place them as layers on top of each other in a new document.</li>
 <li>Make the top layer half transparent and move it until a distinctive point (the focus point) lines up exactly in
 both images. Then set it back to full opacity.</li>
 <li>Crop away the edges created by the shift.</li>
 <li>Turn off the red channel of the right layer – the anaglyph is done.</li>
</ol>
<p><b>{APP_NAME}</b> does exactly these steps automatically: creating the views, setting the focus plane
(<i>Screen plane</i> slider), cropping the edges and separating the color channels – for images and for every
single frame of a video.</p>
"""

HELP_PROGRAM = f"""
<h2>How to use {APP_NAME}</h2>
<ol>
 <li><b>Open a file</b> – drag it into the area on the left or click <i>Choose file</i> (Ctrl+O).
 Supported are videos (MP4, MOV, MKV, AVI) and images (JPG, PNG, BMP, TIFF, WEBP).</li>
 <li><b>Set the source</b> – regular 2D material or existing 3D (side-by-side / over-under).</li>
 <li><b>Adjust the depth</b> and check the <b>preview</b> with your glasses on. For videos you see four frames from
 different points in the film. Clicking a frame enlarges it, clicking again shows all four. With the slider below the
 preview you can look at <b>any position</b> of the video; <i>4 frames</i> brings back the overview.</li>
 <li><b>Choose the output</b> – 3D format, resolution, format, codec and quality.</li>
 <li>Click <b>Export</b> (Ctrl+E) and choose where to save. Progress is shown at the bottom and the conversion
 can be canceled at any time.</li>
</ol>

<h3>The settings in detail</h3>
<table>
<tr><th>Setting</th><th>Meaning</th></tr>
<tr><td>Source</td><td><b>2D</b>: regular image/video, the depth is calculated.<br>
 <b>Side-by-side</b>: left image on the left, right image on the right (full and half SBS are detected automatically).<br>
 <b>Side-by-side crossed</b>: like above, but swapped right|left (cross-view material).<br>
 <b>Over/under</b>: left image on top, right image at the bottom.</td></tr>
<tr><td>Convert only a part</td><td>For videos: set start and end time (hours:minutes:seconds). The buttons
 <i>Set start</i> / <i>Set end</i> take the time from the preview slider. Ideal for a quick test before converting
 a long film. The preview then shows four frames from this part.</td></tr>
<tr><td>3D method</td><td>3D Smart (built in, no download), 3D Deep, 3D Deep Fast or Classic offset (see “3D basics”).
 2D sources only.</td></tr>
<tr><td>Depth (offset)</td><td>Maximum offset as a percentage of the image width. This makes the preview look exactly
 like the finished video, whatever the resolution. Recommended: 1.5 – 3&nbsp;%. Too much causes double images and
 headaches.</td></tr>
<tr><td>Screen plane</td><td>Which depth lies exactly on the screen. Negative values bring the picture forward
 (it pops out), positive values push it back. For stereo sources the slider shifts both views against each other
 (0 = unchanged).</td></tr>
<tr><td>3D format</td><td>Anaglyph for glasses, side-by-side for VR headsets, half side-by-side or half
 over/under for 3D TVs (see “3D basics”).</td></tr>
<tr><td>Glasses</td><td>Red/Cyan, Red/Blue or Red/Green – matching your glasses (anaglyph only).</td></tr>
<tr><td>Color mode</td><td><b>Half-color</b> (default): good colors, little flicker on red areas.<br>
 <b>Dubois</b>: optimized color mixing with the least ghosting, slightly darker.<br>
 <b>Color</b>: full colors, but red areas may flicker.<br>
 <b>Optimized</b>: red is built from green/blue, very calm, red tones suffer.<br>
 <b>Grayscale</b>: no colors, but the cleanest separation.</td></tr>
<tr><td>Swap eyes</td><td>Swaps left and right – in case the depth looks “inside out”.</td></tr>
<tr><td>Crop edges cleanly</td><td>Removes the edge strips created by the shift and enlarges the picture slightly back to
 full size – like step 4 of the manual method.</td></tr>
<tr><td>Resolution</td><td>Original, 720p, 1080p, 2K (1440p) or 4K (2160p). The aspect ratio is kept; for portrait videos
 the value refers to the short side. <b>Videos below 720p are always upscaled to 720p.</b>
 The frame rate always stays exactly as in the original.</td></tr>
<tr><td>Format / codec</td><td>MP4, MOV or MKV with a matching codec (see “Codecs &amp; formats”).
 Images are saved as PNG or JPG.</td></tr>
<tr><td>Quality</td><td>Maximum, High, Standard or Small – controls file size and image quality.</td></tr>
<tr><td>Keep audio</td><td>Copies the audio track of the original into the 3D video.</td></tr>
<tr><td>Full color resolution 4:4:4</td><td>Cleaner red/cyan separation at edges, but larger files and not every
 player (e.g. TVs, phones) can play it.</td></tr>
<tr><td>Graphics card for 3D Deep</td><td>Uses the graphics card for the depth calculation (DirectML on Windows,
 Core ML on Mac) – often 5 to 20 times faster. The result is checked once against the processor; if anything is
 wrong, the processor is used automatically. Not available = no suitable graphics card was found.</td></tr>
<tr><td>Hardware video encoder</td><td>Uses the video encoder of the graphics card (NVIDIA NVENC, Intel Quick Sync,
 AMD AMF, Apple VideoToolbox) for H.264/H.265 – much faster, files are a bit larger at the same quality. If it
 does not work, the software encoder is used automatically.</td></tr>
</table>

<h3>3D effect</h3>
<p>These settings shape the depth map and therefore the character of the 3D picture. They work with 3D Smart,
3D Deep and 3D Deep Fast. The <b>Depth map</b> view shows the effect directly (bright = near).</p>
<table>
<tr><th>Setting</th><th>Meaning</th></tr>
<tr><td>Scene (3D Smart)</td><td>Only shown if the built-in network is missing and 3D Smart uses the classical
 depth cues: Auto, Landscape &amp; outdoors, Subject &amp; close-up, Indoor &amp; rooms or Mixed.</td></tr>
<tr><td>Subject pop-out (3D Smart)</td><td>How much the main subject stands out in front of the background.</td></tr>
<tr><td>Depth emphasis</td><td>Where the depth differences are: <b>+</b> spreads the near objects in the foreground
 (faces, objects get more volume), <b>−</b> spreads the background (landscapes get more distance).</td></tr>
<tr><td>Layering</td><td>0 = natural, smooth depth. Higher values separate near and far parts into clearly distinct
 layers – like a pop-up book or a theatre stage.</td></tr>
<tr><td>Edge softness</td><td>Low = crisp, cut-out edges. High = soft transitions with fewer visible artifacts at edges.</td></tr>
</table>
<p>Together with <i>Depth (offset)</i> (how strong) and <i>Screen plane</i> (in front of or behind the screen) you can
shape the 3D effect exactly the way you like. Save good combinations as a preset.</p>

<h3>Batch conversion</h3>
<p><b>Batch …</b> (bottom right, Ctrl+B) converts several images and videos one after the other with the current
settings. Add files or whole folders (or drag them into the list), choose whether the results are saved next to each
file or into one folder, and click <b>Start</b>. Files whose result already exists can be skipped.</p>

<h3>Presets</h3>
<p><b>Presets ▾</b> (bottom left) saves the current settings under a name, e.g. “Holiday videos” or “VR strong”.
Choosing a preset from the menu loads it again; presets can also be deleted there.</p>

<h3>Reset and appearance</h3>
<p><b>Reset</b> (bottom left) sets all settings back to their defaults – 3D method, depth, screen plane, 3D effect, 3D format,
glasses, color mode, resolution, format, codec and quality. Your presets are kept. The button <b>☀ Light / ☾ Dark</b> at the top right switches between the
light and the dark theme. The program remembers your choice.</p>

<h3>Preview views</h3>
<p><b>3D</b> shows the finished result in the chosen 3D format, <b>Depth map</b> shows the calculated depth
(bright = near, dark = far) and <b>Original</b> shows the source material.</p>

<h3>Setting up 3D Deep</h3>
<p>The first time you choose <i>3D Deep</i> or <i>3D Deep Fast</i>, the model is downloaded once and stored in your
user folder: Depth Anything V2 Small (approx. 99&nbsp;MB, file <code>depth_anything_v2_vits.onnx</code>) or
MiDaS v2.1 small (approx. 66&nbsp;MB, file <code>model-small.onnx</code>). Without internet access you can load such
a file via <i>Choose model file …</i>. After that everything works offline.</p>

<h3>Keyboard shortcuts</h3>
<table>
<tr><td>Ctrl+O</td><td>Open file</td></tr>
<tr><td>Ctrl+E</td><td>Export</td></tr>
<tr><td>Ctrl+B</td><td>Batch conversion</td></tr>
<tr><td>F5</td><td>Refresh preview</td></tr>
<tr><td>F1</td><td>This help</td></tr>
</table>
<p class="muted">On a Mac, use Cmd instead of Ctrl.</p>
"""

HELP_TIPS = """
<h2>Tips &amp; troubleshooting</h2>
<h3>For a good 3D effect</h3>
<ul>
 <li>Start with little depth (approx. 2&nbsp;%) and increase it slowly.</li>
 <li>Set the screen plane so the picture tends to lie behind the screen – that is more comfortable in the long run.</li>
 <li>Calm shots with a clear foreground and background work best. Fast pans are tiring.</li>
 <li>For 2D material, <b>3D Deep</b> gives by far the best result.</li>
 <li>Test long videos first with <i>Convert only a part</i> (e.g. 20 seconds).</li>
 <li>Don't make the room too bright and don't set the screen too dark.</li>
</ul>
<h3>Problems</h3>
<table>
<tr><th>Problem</th><th>Solution</th></tr>
<tr><td>Double images, tired eyes</td><td>Reduce the depth, move the screen plane towards “back”.</td></tr>
<tr><td>Depth looks inside out</td><td>Check the glasses (red on the left!) or enable “Swap eyes”.</td></tr>
<tr><td>Ghosting</td><td>Choose the “Dubois” or “Grayscale” color mode, adjust screen brightness if necessary.</td></tr>
<tr><td>Red areas flicker</td><td>Use the “Half-color” or “Optimized” color mode.</td></tr>
<tr><td>Color fringes / unclean edges in the video</td><td>Choose a higher quality or enable “Full color resolution 4:4:4”.</td></tr>
<tr><td>Smeared image edges</td><td>Enable “Crop edges cleanly”.</td></tr>
<tr><td>Video has no sound</td><td>Check “Keep audio”. Some exotic audio formats are converted to AAC – if that fails,
 the video is saved without sound and a notice is shown.</td></tr>
<tr><td>3D Deep model does not load</td><td>Check your internet connection/firewall or load the file manually.</td></tr>
<tr><td>Conversion takes a long time</td><td>Enable the graphics card and the hardware encoder (Output → Acceleration).
 Without a graphics card, 3D Deep is slow on long videos – use 3D Deep Fast or 3D Smart there.
 4K and H.265 are demanding; for tests use 720p/1080p and only a part of the video.</td></tr>
<tr><td>VR headset shows two pictures side by side</td><td>Switch the video player to “3D side-by-side” (SBS) mode.</td></tr>
<tr><td>3D TV picture looks squeezed</td><td>Use “Half side-by-side” or “Half over/under” and switch the TV to the
 matching 3D mode.</td></tr>
</table>
"""

CODEC_TABLE = """
<table>
<tr><th>Codec</th><th>Container</th><th>Properties</th></tr>
<tr><td><b>H.264 / AVC</b></td><td>MP4, MOV, MKV</td><td>The all-rounder. Plays practically everywhere: Windows, macOS,
 Linux, phones, TVs, YouTube. Good quality at a medium file size. <b>Recommended for most cases.</b></td></tr>
<tr><td><b>H.265 / HEVC</b></td><td>MP4, MOV, MKV</td><td>About 30–50&nbsp;% smaller files at the same quality,
 ideal for 2K/4K. Encoding takes noticeably longer; older devices may not play it.</td></tr>
<tr><td><b>Apple ProRes 422 HQ</b></td><td>MOV</td><td>Editing-friendly professional codec with 10&nbsp;bit. Very large
 files, meant for further editing in Final Cut, Premiere or DaVinci Resolve.</td></tr>
<tr><td><b>FFV1</b></td><td>MKV</td><td>Lossless – no quality loss at all, full color resolution. Huge files,
 ideal for archiving.</td></tr>
</table>
"""

HELP_CODECS = f"""
<h2>Codecs &amp; formats</h2>
<p><b>Containers</b> (MP4, MOV, MKV, AVI) are the “package” of a video file: they hold picture, sound and extra
information. The <b>codec</b> determines how the picture inside is compressed. So the file extension alone does not
tell you whether a device can play the video.</p>

<h3>Containers</h3>
<table>
<tr><th>Format</th><th>Description</th></tr>
<tr><td><b>MP4</b></td><td>The most widespread format, ideal for sharing and for phones/TVs.</td></tr>
<tr><td><b>MOV</b></td><td>Apple QuickTime format, standard in the Mac/editing world, required for ProRes.</td></tr>
<tr><td><b>MKV</b></td><td>Matroska – open and very flexible, accepts almost any codec and any audio track.</td></tr>
<tr><td><b>AVI</b></td><td>Old Windows format. Can be read, but is no longer used for output.</td></tr>
</table>

<h3>Video codecs</h3>
{CODEC_TABLE}

<h3>Quality levels</h3>
<p>H.264/H.265 use constant quality (CRF) – simple scenes become small, complex ones get more data.
<b>Maximum</b> ≈ CRF&nbsp;14, <b>High</b> ≈ 18 (visually almost lossless), <b>Standard</b> ≈ 22,
<b>Small</b> ≈ 26. ProRes and FFV1 have fixed quality.</p>

<h3>Why color resolution matters for 3D</h3>
<p>Almost all videos store color at only half resolution (<b>4:2:0</b>), while brightness is stored in full.
With anaglyphs, however, the 3D information lives precisely in the red and cyan colors – fine edges can therefore
show slight color fringes. With <b>4:4:4</b> the full color resolution is kept (always with FFV1, with ProRes as
ProRes 4444). Downside: larger files and limited playback support.</p>

<h3>Audio</h3>
<p>For MP4/MOV with H.264/H.265 the audio is stored as <b>AAC</b> (192&nbsp;kbit/s). For MKV the original audio
track is copied unchanged whenever possible. ProRes gets uncompressed <b>PCM</b> audio, FFV1 lossless <b>FLAC</b>.</p>

<h3>Resolutions</h3>
<table>
<tr><th>Selection</th><th>Landscape (16:9)</th><th>Note</th></tr>
<tr><td>720p (HD)</td><td>1280 × 720</td><td>Minimum – smaller videos are upscaled to 720p</td></tr>
<tr><td>1080p (Full HD)</td><td>1920 × 1080</td><td>Standard for most screens</td></tr>
<tr><td>2K (1440p / QHD)</td><td>2560 × 1440</td><td>Cinema 2K (2048 × 1080) is a different format</td></tr>
<tr><td>4K (UHD)</td><td>3840 × 2160</td><td>Very large files, long processing time</td></tr>
</table>
<p>With the 3D format <b>side-by-side</b> the width doubles (e.g. 1080p → 3840 × 1080, 4K → 7680 × 2160).
Very wide videos (over 4096 pixels) should be saved as H.265 – many devices do not play H.264 in this size, and
hardware encoders for H.264 only work up to 4096 pixels.</p>
<p>Other aspect ratios and portrait videos are scaled accordingly – the short side is what counts.
The <b>frame rate</b> (e.g. 23.976 / 25 / 29.97 / 50 / 60&nbsp;fps) is always taken exactly from the original.</p>
"""

INFO_HTML = f"""
<p><b>{APP_NAME}</b> converts images and videos into 3D – as anaglyphs for red-cyan, red-blue and red-green
glasses, as side-by-side for VR headsets or as half side-by-side / over-under for 3D TVs. It works with regular
2D material or with existing side-by-side or over/under 3D.</p>

<h3>License</h3>
<p><b>Freeware – free for private use.</b> You may use the program privately, copy it and pass it on unchanged
free of charge. For commercial use, please ask {PUBLISHER} first.
Use at your own risk, without warranty.</p>

<h3>Codecs at a glance</h3>
{CODEC_TABLE}
<p class="muted">Containers: MP4 (plays everywhere) · MOV (Apple/editing, ProRes) · MKV (flexible, lossless possible).
Input formats are MP4, MOV, MKV and AVI. The frame rate always matches the source.</p>

<h3>Components used</h3>
<table>
<tr><td>Qt for Python (PySide6)</td><td>LGPL v3</td></tr>
<tr><td>OpenCV</td><td>Apache 2.0</td></tr>
<tr><td>NumPy</td><td>BSD</td></tr>
<tr><td>FFmpeg (via imageio-ffmpeg)</td><td>LGPL/GPL – includes x264 and x265 (GPL)</td></tr>
<tr><td>ONNX Runtime</td><td>MIT</td></tr>
<tr><td>Depth Anything V2 Small (3D Deep), ONNX export by fabio-sim</td><td>Apache 2.0</td></tr>
<tr><td>MiDaS v2.1 small (3D Deep Fast, Intel ISL)</td><td>MIT</td></tr>
<tr><td>3D Smart network (own model, distilled from Depth Anything V2 on COCO 2017 images)</td><td>IT-DUMMKÖPFEN</td></tr>
</table>
<p class="muted">These components are subject to their own licenses. Source code is available from the
respective projects.</p>
"""

ABOUT_LINE = f"Version {APP_VERSION} · A program by {PUBLISHER}"
