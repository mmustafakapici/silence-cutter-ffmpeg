import av
import numpy as np
import argparse
import os
import xml.etree.ElementTree as ET
from tqdm import tqdm

def get_margin_preset(preset_name):
    presets = {
        'fast': (0.0, 0.2),  # (margin_sec, min_duration_sec)
        'standard': (0.2, 0.4),
        'natural': (0.5, 0.7),
        'slow': (1.0, 1.2),
    }
    return presets.get(preset_name, presets['standard'])

def get_threshold_preset(preset_name):
    presets = {
        'low': -50.0,
        'medium': -40.0,
        'high': -30.0,
    }
    return presets.get(preset_name, presets['medium'])

def get_video_info(video_path):
    """
    Video dosyasının çözünürlük, kare hızı ve toplam süre gibi bilgilerini alır.
    """
    try:
        container = av.open(video_path)
        video_stream = next(s for s in container.streams if s.type == 'video')

        fps_rational = video_stream.average_rate
        fps = round(fps_rational.numerator / fps_rational.denominator)

        if video_stream.frames is not None:
            duration_frames = video_stream.frames
        elif container.duration is not None:
            duration_frames = int(container.duration * fps_rational.numerator / fps_rational.denominator)
        else:
            duration_frames = 0
            container.seek(0)
            for frame in container.decode(video_stream):
                duration_frames += 1
            container.seek(0)

        info = {
            'width': video_stream.width,
            'height': video_stream.height,
            'fps': fps,
            'duration_frames': duration_frames
        }
        container.close()
        return info

    except Exception as e:
        print(f"Video bilgileri alınırken hata oluştu: {e}")
        return None

def analyze_audio(video_path, silence_threshold_db, margin_sec, min_duration_sec):
    """
    Video dosyasındaki sessiz kısımları analiz eder.
    """
    silence_threshold_linear = 10**(silence_threshold_db / 20.0)
    try:
        container = av.open(video_path, 'r')
    except av.AVError as e:
        print(f"Hata: {e}")
        return []

    audio_stream = next(s for s in container.streams if s.type == 'audio')
    total_frames = audio_stream.frames
    
    if audio_stream.duration is not None:
        duration_sec = audio_stream.duration * audio_stream.time_base
    else:
        duration_sec = float('inf')

    silence_intervals = []
    in_silence = False
    silence_start_time = 0

    print("Ses akışı işleniyor...")

    with tqdm(total=total_frames, unit='frames') as pbar:
        for frame in container.decode(audio_stream):
            if frame.samples == 0:
                pbar.update(1)
                continue
            
            volume = np.abs(frame.to_ndarray()).max()
            current_time = frame.time

            if volume < silence_threshold_linear:
                if not in_silence:
                    silence_start_time = current_time
                    in_silence = True
            else:
                if in_silence:
                    silence_end_time = current_time
                    
                    if silence_end_time - silence_start_time > min_duration_sec:
                        start_of_cut = silence_start_time + margin_sec
                        end_of_cut = silence_end_time - margin_sec
                        
                        if end_of_cut > start_of_cut:
                            silence_intervals.append((start_of_cut, end_of_cut))
                        
                    in_silence = False
            
            pbar.update(frame.samples)

    container.close()

    audible_intervals = []
    current_time = 0.0
    for silent_start, silent_end in silence_intervals:
        if silent_start > current_time:
            audible_intervals.append((current_time, silent_start))
        current_time = silent_end
    
    if duration_sec != float('inf') and current_time < duration_sec:
        audible_intervals.append((current_time, duration_sec))

    return audible_intervals

def create_fcpxml(video_path, audible_intervals, video_info):
    """Bulunan sesli aralıklar için FCPXML dosyası oluşturur."""
    if not video_info or 'fps' not in video_info:
        raise ValueError("Video bilgileri alınamadı.")

    video_filename = os.path.basename(video_path)
    fps_numerator = video_info['fps']
    
    absolute_path = os.path.abspath(video_path).replace('\\', '/')
    file_uri = f"file:///{absolute_path}"
    
    fcpxml = ET.Element('fcpxml', version="1.11")
    resources = ET.SubElement(fcpxml, 'resources')
    
    ET.SubElement(resources, 'format', height=str(video_info['height']), 
                  id="r1", colorSpace="1-1-1 (Rec. 709)",
                  width=str(video_info['width']), frameDuration=f"1/{fps_numerator}s")
    
    asset_duration_frames = video_info['duration_frames']
    
    ET.SubElement(resources, 'asset', id="r2", name=video_filename.split('.')[0], 
                  src=file_uri,
                  format="r1", hasAudio="1", audioSources="1", 
                  audioChannels="2", hasVideo="1", start="0s",
                  duration=f"{asset_duration_frames}/{fps_numerator}s")
    
    ET.SubElement(resources, 'media-rep', src=file_uri, kind="original-media")

    library = ET.SubElement(fcpxml, 'library')
    event = ET.SubElement(library, 'event', name="Auto Cut Media Group")
    project = ET.SubElement(event, 'project', name=video_filename.split('.')[0])
    
    sequence = ET.SubElement(project, 'sequence', tcStart="0s", format="r1", 
                             tcFormat="NDF", audioLayout="stereo", audioRate="48k")
    spine = ET.SubElement(sequence, 'spine')

    current_offset_frames = 0
    
    for start_sec, end_sec in audible_intervals:
        start_frames = int(start_sec * fps_numerator)
        duration_frames = int((end_sec - start_sec) * fps_numerator)
        
        asset_clip = ET.SubElement(spine, 'asset-clip',
                                   offset=f"{current_offset_frames}/{fps_numerator}s",
                                   duration=f"{duration_frames}/{fps_numerator}s",
                                   tcFormat="NDF",
                                   start=f"{start_frames}/{fps_numerator}s",
                                   name=video_filename.split('.')[0],
                                   ref="r2")
        
        current_offset_frames += duration_frames

    tree = ET.ElementTree(fcpxml)
    ET.indent(tree, space="  ", level=0)
    return tree

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Video dosyasındaki sessiz kısımları analiz eder.')
    parser.add_argument('video_path', type=str, help='Analiz edilecek video dosyasının yolu.')
    parser.add_argument('--margin-preset', type=str, default='standard',
                        choices=['fast', 'standard', 'natural', 'slow'],
                        help='Sessizlik kesiminin yumuşaklığı. "fast", "standard" veya "natural" olabilir. Varsayılan: standard')
    parser.add_argument('--threshold-preset', type=str, default='medium',
                        choices=['low', 'medium', 'high'],
                        help='Sessizlik eşiği hassasiyeti. "low", "medium" veya "high" olabilir. Varsayılan: medium')
    parser.add_argument('--output-file', type=str,
                        help='Çıktı dosyasının adı. Belirtilmezse otomatik olarak .fcpxml uzantısı ile oluşturulur.')
    
    args = parser.parse_args()
    
    margin, min_duration = get_margin_preset(args.margin_preset.lower())
    threshold = get_threshold_preset(args.threshold_preset.lower())
    
    print(f"Analiz edilecek dosya: {args.video_path}")
    print(f"Kullanılan Ayarlar: Eşik -> {args.threshold_preset.lower()} ({threshold} dB), Margin -> {args.margin_preset.lower()} ({margin} s)")
    
    video_info = get_video_info(args.video_path)
    if not video_info or 'fps' not in video_info:
        print("Kare hızı belirlenemedi. Lütfen geçerli bir video dosyası sağlayın.")
    else:
        audible_parts = analyze_audio(args.video_path, threshold, margin, min_duration)
        
        if not audible_parts:
            print("\nSesli aralık bulunamadı. Boş bir FCPXML dosyası oluşturulacak.")
        
        if args.output_file:
            output_filename = args.output_file
        else:
            base_name = os.path.splitext(os.path.basename(args.video_path))[0]
            output_filename = f"{base_name}_{args.threshold_preset.lower()}_{args.margin_preset.lower()}_cut.fcpxml"

        try:
            xml_tree = create_fcpxml(args.video_path, audible_parts, video_info)
            xml_tree.write(output_filename, encoding="UTF-8", xml_declaration=True)
            print(f"\nKesim listesi '{output_filename}' dosyasına başarıyla yazıldı.")
        except Exception as e:
            print(f"Dosya yazma hatası: {e}")

    print("İşlem tamamlandı.")
    