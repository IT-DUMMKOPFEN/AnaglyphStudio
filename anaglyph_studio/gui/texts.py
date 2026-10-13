"""Texte für Hilfe und Info (HTML für QTextBrowser)."""
from .. import APP_NAME, APP_VERSION, PUBLISHER

HELP_BASICS = f"""
<h2>Wie funktionieren 3D-Bilder für die Rot-Cyan-Brille?</h2>
<p>Ein <b>Anaglyphenbild</b> enthält zwei Ansichten desselben Motivs in einem einzigen Bild –
eine für das linke und eine für das rechte Auge. Beide Ansichten sind leicht seitlich gegeneinander
verschoben, genau wie unsere Augen die Welt aus zwei etwa 6,5&nbsp;cm auseinanderliegenden Punkten sehen.</p>
<p>Damit jedes Auge nur „sein“ Bild bekommt, werden die Ansichten in Komplementärfarben eingefärbt:</p>
<ul>
 <li>Das <span class="red">linke Auge</span> schaut durch das <span class="red">rote Glas</span> und sieht den Rot-Anteil.</li>
 <li>Das <span class="cyan">rechte Auge</span> schaut durch das <span class="cyan">cyanfarbene Glas</span> (Blau + Grün) und sieht den Cyan-Anteil.</li>
</ul>
<p>Das Gehirn setzt die beiden leicht unterschiedlichen Bilder zu einem räumlichen Eindruck zusammen.
Je größer die Verschiebung (der <b>Versatz</b> oder die <b>Parallaxe</b>), desto stärker die Tiefe.</p>

<h3>Brillentypen</h3>
<table>
<tr><th>Brille</th><th>Hinweis</th></tr>
<tr><td>Rot / Cyan</td><td>Heutiger Standard. Beste Farbwiedergabe – alle Farbmodi verfügbar.</td></tr>
<tr><td>Rot / Blau</td><td>Ältere Brillen. Bild wird in Graustufen aufgeteilt.</td></tr>
<tr><td>Rot / Grün</td><td>Klassische Brille aus Heften und Büchern. Ebenfalls in Graustufen.</td></tr>
</table>
<p>Faustregel: <b>Rot gehört immer vor das linke Auge.</b> Sitzt die Brille falsch herum, wirkt das Bild
flach oder die Tiefe ist umgedreht.</p>

<h3>Woher kommt die Tiefe?</h3>
<p><b>1. Echte Stereo-Aufnahmen</b> – zwei Fotos oder Videos, die mit etwa Augenabstand nebeneinander
aufgenommen wurden (zwei Kameras, 3D-Kamera oder eine verschobene Kamera auf dem Stativ). Solches Material
liegt oft als <i>Side-by-Side</i> (links | rechts) oder <i>Over/Under</i> (oben | unten) vor. Das ergibt die
echteste Tiefe – das Programm muss die beiden Hälften nur noch einfärben und übereinanderlegen.</p>
<p><b>2. Umwandlung aus normalem 2D-Material</b> – hier fehlt die zweite Ansicht und muss errechnet werden:</p>
<ul>
 <li><b>Klassischer Versatz</b>: So wie in Photoshop oder GIMP. Das Bild wird einmal kopiert, eine Kopie nur
 im Rotkanal, die andere nur im Cyan-Kanal gezeigt und waagerecht verschoben. Das ganze Bild schwebt dann als
 <i>eine</i> Ebene hinter oder vor dem Bildschirm – nett, aber ohne echte Tiefenstaffelung.</li>
 <li><b>Perspektive (schnell)</b>: Das Programm schätzt mit einfachen Regeln eine Tiefenkarte (unten ist eher
 nah, oben eher fern, das Motiv in der Mitte etwas näher) und verschiebt jeden Bildpunkt einzeln.</li>
 <li><b>KI-Tiefe (MiDaS)</b>: Ein neuronales Netz erkennt für jeden Bildpunkt, wie weit er entfernt ist.
 Das liefert die überzeugendste Tiefe aus 2D-Material. Läuft komplett offline auf deinem Rechner.</li>
</ul>

<h3>Die Bildschirmebene (Konvergenz)</h3>
<p>Alles, was in beiden Ansichten an derselben Stelle liegt, erscheint genau <b>auf</b> dem Bildschirm.
Objekte mit gekreuzter Parallaxe kommen <b>aus</b> dem Bildschirm heraus, Objekte mit ungekreuzter Parallaxe
liegen <b>dahinter</b>. Angenehm ist meist, wenn das Bild leicht hinter dem Bildschirm liegt und nur wenig
herauskommt – vor allem an den Bildrändern, sonst „schneidet“ der Rahmen das Objekt ab (Fensterverletzung).</p>

<h3>Die Methode von Hand (z.&nbsp;B. in Photoshop)</h3>
<ol>
 <li>Zwei Fotos im Augenabstand aufnehmen (Stativ hilft) und als „links“ und „rechts“ benennen.</li>
 <li>Beide Bilder auf exakt dieselbe Größe zuschneiden und als Ebenen übereinander in ein neues Dokument legen.</li>
 <li>Die obere Ebene halb durchsichtig machen und so verschieben, dass ein markanter Punkt (der Fokuspunkt)
 in beiden Bildern genau übereinanderliegt. Danach wieder auf volle Deckkraft stellen.</li>
 <li>Die durch das Verschieben entstandenen Ränder abschneiden.</li>
 <li>Bei der rechten Ebene den Rotkanal abschalten – fertig ist das Anaglyphenbild.</li>
</ol>
<p><b>{APP_NAME}</b> erledigt genau diese Schritte automatisch: Ansichten erzeugen, Fokusebene setzen
(Regler <i>Bildschirmebene</i>), Ränder beschneiden und die Farbkanäle trennen – für Bilder und für jedes
einzelne Bild eines Videos.</p>
"""

HELP_PROGRAM = f"""
<h2>So benutzt du {APP_NAME}</h2>
<ol>
 <li><b>Datei öffnen</b> – in den Bereich links ziehen oder <i>Datei auswählen</i> klicken (Strg+O).
 Eingelesen werden Videos (MP4, MOV, MKV, AVI) und Bilder (JPG, PNG, BMP, TIFF, WEBP).</li>
 <li><b>Quelle festlegen</b> – normales 2D-Material oder schon vorhandenes 3D (Side-by-Side / Over-Under).</li>
 <li><b>Tiefe einstellen</b> und mit der Brille in der <b>Vorschau</b> prüfen. Bei Videos siehst du vier Bilder
 aus verschiedenen Stellen des Films. Ein Klick auf ein Bild vergrößert es, ein weiterer Klick zeigt wieder alle.</li>
 <li><b>Ausgabe wählen</b> – Auflösung, Format, Codec und Qualität.</li>
 <li><b>Exportieren</b> klicken (Strg+E) und den Speicherort wählen. Der Fortschritt wird unten angezeigt,
 die Umwandlung kann jederzeit abgebrochen werden.</li>
</ol>

<h3>Die Einstellungen im Einzelnen</h3>
<table>
<tr><th>Einstellung</th><th>Bedeutung</th></tr>
<tr><td>Quelle</td><td><b>2D</b>: normales Bild/Video, die Tiefe wird berechnet.<br>
 <b>Side-by-Side</b>: linkes Bild links, rechtes Bild rechts (Full- und Half-SBS werden automatisch erkannt).<br>
 <b>Side-by-Side gekreuzt</b>: wie oben, aber rechts|links vertauscht (Kreuzblick-Material).<br>
 <b>Over/Under</b>: linkes Bild oben, rechtes Bild unten.</td></tr>
<tr><td>3D-Methode</td><td>Klassischer Versatz, Perspektive oder KI-Tiefe (siehe „Grundlagen“).
 Nur bei 2D-Quellen.</td></tr>
<tr><td>Tiefe (Versatz)</td><td>Maximaler Versatz in Prozent der Bildbreite. Dadurch sieht die Vorschau genauso aus
 wie das fertige Video, egal welche Auflösung. Empfehlung: 1,5 – 3&nbsp;%. Zu viel führt zu Doppelbildern
 und Kopfschmerzen.</td></tr>
<tr><td>Bildschirmebene</td><td>Welche Tiefe genau auf dem Bildschirm liegt. Negative Werte holen das Bild nach
 vorn (es kommt heraus), positive Werte schieben es nach hinten. Bei Stereo-Quellen verschiebt der Regler beide
 Ansichten gegeneinander (0 = unverändert).</td></tr>
<tr><td>Brille</td><td>Rot/Cyan, Rot/Blau oder Rot/Grün – passend zu deiner Brille.</td></tr>
<tr><td>Farbmodus</td><td><b>Halbfarbe</b> (Standard): gute Farben, wenig Flimmern bei roten Flächen.<br>
 <b>Dubois</b>: optimierte Farbmischung mit den wenigsten Geisterbildern, etwas dunkler.<br>
 <b>Farbe</b>: volle Farben, rote Flächen können aber flimmern.<br>
 <b>Optimiert</b>: Rot wird aus Grün/Blau gebildet, sehr ruhig, Rottöne leiden.<br>
 <b>Graustufen</b>: keine Farben, dafür die sauberste Trennung.</td></tr>
<tr><td>Augen tauschen</td><td>Vertauscht links und rechts – falls die Tiefe „falsch herum“ wirkt.</td></tr>
<tr><td>Ränder beschneiden</td><td>Schneidet die durch das Verschieben entstehenden Randstreifen ab und vergrößert
 das Bild minimal wieder auf die volle Größe – wie Schritt 4 der Handmethode.</td></tr>
<tr><td>Auflösung</td><td>Original, 720p, 1080p, 2K (1440p) oder 4K (2160p). Das Seitenverhältnis bleibt erhalten,
 bei Hochkant-Videos bezieht sich der Wert auf die kurze Seite. <b>Videos unter 720p werden immer auf 720p
 hochskaliert.</b> Die Bildrate bleibt immer exakt wie im Original.</td></tr>
<tr><td>Format / Codec</td><td>MP4, MOV oder MKV mit passendem Codec (siehe „Codecs &amp; Formate“).
 Bilder werden als PNG oder JPG gespeichert.</td></tr>
<tr><td>Qualität</td><td>Maximal, Hoch, Standard oder Klein – steuert Dateigröße und Bildqualität.</td></tr>
<tr><td>Ton übernehmen</td><td>Kopiert die Tonspur des Originals in das 3D-Video.</td></tr>
<tr><td>Volle Farbauflösung 4:4:4</td><td>Bessere Rot/Cyan-Trennung an Kanten, aber größere Dateien und nicht jeder
 Player (z.&nbsp;B. Fernseher, Handys) spielt das ab.</td></tr>
</table>

<h3>Vorschau-Ansichten</h3>
<p><b>3D</b> zeigt das fertige Anaglyphenbild, <b>Tiefenkarte</b> zeigt die berechnete Tiefe
(hell = nah, dunkel = fern) und <b>Original</b> das Ausgangsmaterial.</p>

<h3>KI-Tiefe einrichten</h3>
<p>Beim ersten Wählen von <i>KI-Tiefe</i> wird das Modell MiDaS (ca. 65&nbsp;MB) einmalig aus dem Internet geladen
und im Benutzerordner gespeichert. Ohne Internet kannst du eine bereits vorhandene Datei
<code>model-small.onnx</code> über <i>Modelldatei wählen …</i> einbinden. Danach arbeitet alles offline.</p>

<h3>Tastenkürzel</h3>
<table>
<tr><td>Strg+O</td><td>Datei öffnen</td></tr>
<tr><td>Strg+E</td><td>Exportieren</td></tr>
<tr><td>F5</td><td>Vorschau neu berechnen</td></tr>
<tr><td>F1</td><td>Diese Hilfe</td></tr>
</table>
<p class="muted">Auf dem Mac entspricht Strg der Cmd-Taste.</p>
"""

HELP_TIPS = """
<h2>Tipps &amp; Fehlerbehebung</h2>
<h3>Für einen guten 3D-Effekt</h3>
<ul>
 <li>Mit wenig Tiefe anfangen (ca. 2&nbsp;%) und langsam steigern.</li>
 <li>Die Bildschirmebene so wählen, dass das Bild eher hinter dem Bildschirm liegt – das ist auf Dauer angenehmer.</li>
 <li>Ruhige Aufnahmen mit klarem Vorder- und Hintergrund wirken am besten. Schnelle Schwenks strengen an.</li>
 <li>Für 2D-Material liefert <b>KI-Tiefe</b> den mit Abstand besten Eindruck.</li>
 <li>Den Raum nicht zu hell machen und den Bildschirm nicht zu dunkel stellen.</li>
</ul>
<h3>Probleme</h3>
<table>
<tr><th>Problem</th><th>Lösung</th></tr>
<tr><td>Doppelbilder, Augen ermüden</td><td>Tiefe verringern, Bildschirmebene Richtung „hinten“ schieben.</td></tr>
<tr><td>Tiefe wirkt falsch herum</td><td>Brille prüfen (Rot links!) oder „Augen tauschen“ aktivieren.</td></tr>
<tr><td>Geisterbilder (Ghosting)</td><td>Farbmodus „Dubois“ oder „Graustufen“ wählen, ggf. Bildschirm-Helligkeit anpassen.</td></tr>
<tr><td>Rote Flächen flimmern</td><td>Farbmodus „Halbfarbe“ oder „Optimiert“ verwenden.</td></tr>
<tr><td>Farbsäume / Kanten unsauber im Video</td><td>Höhere Qualität wählen oder „Volle Farbauflösung 4:4:4“ einschalten.</td></tr>
<tr><td>Bildränder verschmiert</td><td>„Ränder beschneiden“ einschalten.</td></tr>
<tr><td>Video hat keinen Ton</td><td>„Ton übernehmen“ prüfen. Manche exotischen Tonformate werden nach AAC umgewandelt –
 klappt das nicht, wird das Video ohne Ton gespeichert und ein Hinweis angezeigt.</td></tr>
<tr><td>KI-Modell lädt nicht</td><td>Internetverbindung/Firewall prüfen oder die Datei manuell einbinden.</td></tr>
<tr><td>Umwandlung dauert lange</td><td>4K und H.265 sind rechenintensiv. Für Tests 720p/1080p und H.264 verwenden.</td></tr>
</table>
"""

CODEC_TABLE = """
<table>
<tr><th>Codec</th><th>Container</th><th>Eigenschaften</th></tr>
<tr><td><b>H.264 / AVC</b></td><td>MP4, MOV, MKV</td><td>Der Allrounder. Läuft praktisch überall: Windows, macOS,
 Linux, Handy, Fernseher, YouTube. Gute Qualität bei mittlerer Dateigröße. <b>Empfehlung für die meisten Fälle.</b></td></tr>
<tr><td><b>H.265 / HEVC</b></td><td>MP4, MOV, MKV</td><td>Etwa 30–50&nbsp;% kleinere Dateien bei gleicher Qualität,
 ideal für 2K/4K. Kodieren dauert deutlich länger; ältere Geräte spielen es evtl. nicht ab.</td></tr>
<tr><td><b>Apple ProRes 422 HQ</b></td><td>MOV</td><td>Schnittfreundlicher Profi-Codec mit 10&nbsp;Bit. Sehr große Dateien,
 gedacht zur Weiterverarbeitung in Final Cut, Premiere oder DaVinci Resolve.</td></tr>
<tr><td><b>FFV1</b></td><td>MKV</td><td>Verlustfrei – keinerlei Qualitätsverlust, volle Farbauflösung. Riesige Dateien,
 ideal zum Archivieren.</td></tr>
</table>
"""

HELP_CODECS = f"""
<h2>Codecs &amp; Formate</h2>
<p><b>Container</b> (MP4, MOV, MKV, AVI) sind die „Verpackung“ einer Videodatei: Sie enthalten Bild, Ton und
Zusatzinfos. Der <b>Codec</b> bestimmt, wie das Bild darin komprimiert ist. Die Dateiendung allein sagt also noch
nicht, ob ein Gerät das Video abspielen kann.</p>

<h3>Container</h3>
<table>
<tr><th>Format</th><th>Beschreibung</th></tr>
<tr><td><b>MP4</b></td><td>Am weitesten verbreitet, ideal zum Teilen und für Mobilgeräte/Fernseher.</td></tr>
<tr><td><b>MOV</b></td><td>Apple QuickTime-Format, Standard im Mac-/Schnitt-Umfeld, nötig für ProRes.</td></tr>
<tr><td><b>MKV</b></td><td>Matroska – offen und sehr flexibel, nimmt fast jeden Codec und jede Tonspur auf.</td></tr>
<tr><td><b>AVI</b></td><td>Altes Windows-Format. Wird eingelesen, aber nicht mehr ausgegeben.</td></tr>
</table>

<h3>Video-Codecs</h3>
{CODEC_TABLE}

<h3>Qualitätsstufen</h3>
<p>Bei H.264/H.265 wird mit konstanter Qualität (CRF) gearbeitet – einfache Szenen werden klein, aufwendige
bekommen mehr Daten. <b>Maximal</b> ≈ CRF&nbsp;14, <b>Hoch</b> ≈ 18 (visuell nahezu verlustfrei),
<b>Standard</b> ≈ 22, <b>Klein</b> ≈ 26. ProRes und FFV1 haben feste Qualität.</p>

<h3>Warum Farbauflösung bei 3D wichtig ist</h3>
<p>Fast alle Videos speichern Farbe nur in halber Auflösung (<b>4:2:0</b>), die Helligkeit dagegen voll. Bei
Anaglyphen steckt die 3D-Information aber gerade in den Farben Rot und Cyan – an feinen Kanten kann es dadurch
zu leichten Farbsäumen kommen. Mit <b>4:4:4</b> bleibt die volle Farbauflösung erhalten (bei FFV1 immer,
bei ProRes als ProRes 4444). Nachteil: größere Dateien und eingeschränkte Abspielbarkeit.</p>

<h3>Ton</h3>
<p>Bei MP4/MOV mit H.264/H.265 wird der Ton als <b>AAC</b> (192&nbsp;kbit/s) gespeichert. Bei MKV wird die
Original-Tonspur nach Möglichkeit unverändert übernommen. ProRes erhält unkomprimierten <b>PCM</b>-Ton,
FFV1 verlustfreies <b>FLAC</b>.</p>

<h3>Auflösungen</h3>
<table>
<tr><th>Auswahl</th><th>Querformat (16:9)</th><th>Hinweis</th></tr>
<tr><td>720p (HD)</td><td>1280 × 720</td><td>Minimum – kleinere Videos werden auf 720p hochskaliert</td></tr>
<tr><td>1080p (Full HD)</td><td>1920 × 1080</td><td>Standard für die meisten Bildschirme</td></tr>
<tr><td>2K (1440p / QHD)</td><td>2560 × 1440</td><td>Kino-2K (2048 × 1080) ist ein anderes Format</td></tr>
<tr><td>4K (UHD)</td><td>3840 × 2160</td><td>Sehr große Dateien, lange Rechenzeit</td></tr>
</table>
<p>Andere Seitenverhältnisse und Hochkant-Videos werden passend skaliert – maßgeblich ist die kurze Seite.
Die <b>Bildrate</b> (z.&nbsp;B. 23,976 / 25 / 29,97 / 50 / 60&nbsp;fps) wird immer exakt vom Original übernommen.</p>
"""

INFO_HTML = f"""
<p><b>{APP_NAME}</b> wandelt Bilder und Videos in 3D-Anaglyphen für Rot-Cyan-, Rot-Blau- und Rot-Grün-Brillen um –
aus normalem 2D-Material oder aus vorhandenem Side-by-Side- bzw. Over/Under-3D.</p>

<h3>Lizenz</h3>
<p><b>Freeware – kostenlos für den privaten Gebrauch.</b> Du darfst das Programm privat nutzen, kopieren und
unverändert kostenlos weitergeben. Für eine gewerbliche Nutzung bitte vorher bei {PUBLISHER} nachfragen.
Die Nutzung erfolgt auf eigene Gefahr, ohne Gewähr.</p>

<h3>Codecs auf einen Blick</h3>
{CODEC_TABLE}
<p class="muted">Container: MP4 (überall abspielbar) · MOV (Apple/Schnitt, ProRes) · MKV (flexibel, verlustfrei möglich).
Eingelesen werden MP4, MOV, MKV und AVI. Die Bildrate entspricht immer der Quelle.</p>

<h3>Verwendete Komponenten</h3>
<table>
<tr><td>Qt for Python (PySide6)</td><td>LGPL v3</td></tr>
<tr><td>OpenCV</td><td>Apache 2.0</td></tr>
<tr><td>NumPy</td><td>BSD</td></tr>
<tr><td>FFmpeg (über imageio-ffmpeg)</td><td>LGPL/GPL – enthält x264 und x265 (GPL)</td></tr>
<tr><td>ONNX Runtime</td><td>MIT</td></tr>
<tr><td>MiDaS Tiefenmodell (Intel ISL)</td><td>MIT</td></tr>
</table>
<p class="muted">Die genannten Komponenten unterliegen ihren eigenen Lizenzen. Quelltexte sind bei den jeweiligen
Projekten erhältlich.</p>
"""

ABOUT_LINE = f"Version {APP_VERSION} · Ein Programm von {PUBLISHER}"
