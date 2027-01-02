#!/usr/bin/env python3
import os
import sys
import argparse
from PIL import Image

def optimize_image(input_path, output_path, aspect_ratio_str=None, max_width=800, quality=82):
    """
    Optimizes a raw photoshoot image for the web:
    - Crops to a target aspect ratio (e.g. 4:3, 16:9, 1:1) from the center.
    - Resizes to a web-friendly width (default 800px).
    - Compresses and converts to WebP.
    """
    if not os.path.exists(input_path):
        print(f"Error: Input file '{input_path}' does not exist.")
        return False

    try:
        with Image.open(input_path) as img:
            # 1. Handle Auto-Orientation (Exif)
            try:
                # Transpose image based on orientation tag
                from PIL import ImageOps
                img = ImageOps.exif_transpose(img)
            except Exception as e:
                print(f"Warning (Exif transpose): {e}")

            w, h = img.size
            print(f"Original size: {w}x{h} ({w/h:.3f} aspect ratio)")

            # 2. Crop to desired aspect ratio
            if aspect_ratio_str:
                try:
                    parts = aspect_ratio_str.split(':')
                    target_aspect = float(parts[0]) / float(parts[1])
                except Exception:
                    print(f"Error: Invalid aspect ratio format '{aspect_ratio_str}'. Use '4:3', '16:9', etc.")
                    return False

                current_aspect = w / h
                if current_aspect > target_aspect:
                    # Current image is wider than target aspect ratio -> Crop sides
                    new_w = int(h * target_aspect)
                    left = (w - new_w) // 2
                    right = left + new_w
                    img = img.crop((left, 0, right, h))
                    print(f"Cropped width from {w} to {new_w} (centered)")
                elif current_aspect < target_aspect:
                    # Current image is taller than target aspect ratio -> Crop top/bottom
                    new_h = int(w / target_aspect)
                    top = (h - new_h) // 2
                    bottom = top + new_h
                    img = img.crop((0, top, w, bottom))
                    print(f"Cropped height from {h} to {new_h} (centered)")
                else:
                    print("Aspect ratio matches exactly. No cropping needed.")

            # 3. Resize
            w, h = img.size
            if w > max_width:
                new_h = int(h * (max_width / w))
                img = img.resize((max_width, new_h), Image.Resampling.LANCZOS)
                print(f"Resized image to: {max_width}x{new_h}")
            else:
                print(f"Image width ({w}px) is already below target width ({max_width}px). No resizing needed.")

            # 4. Save as WebP
            # Ensure target directory exists
            out_dir = os.path.dirname(output_path)
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)

            img.save(output_path, "WEBP", quality=quality)
            
            size_raw = os.path.getsize(input_path) / (1024 * 1024)
            size_webp = os.path.getsize(output_path) / 1024
            print(f"Successfully saved to: {output_path}")
            print(f"Size reduced from {size_raw:.2f} MB to {size_webp:.1f} KB ({((size_raw * 1024 - size_webp)/(size_raw * 1024))*100:.1f}% reduction)")
            return True

    except Exception as e:
        print(f"Error processing image: {e}")
        return False

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="La Hidrocálida - Image Optimizer")
    parser.add_argument("--input", required=True, help="Path to the raw JPEG/PNG image")
    parser.add_argument("--output", required=True, help="Path where the optimized WebP will be saved")
    parser.add_argument("--aspect", help="Target aspect ratio (e.g. '4:3' for menu, '16:9' for banners, '1:1' for square)")
    parser.add_argument("--width", type=int, default=800, help="Target width in pixels (default: 800)")
    parser.add_argument("--quality", type=int, default=82, help="WebP quality index 1-100 (default: 82)")
    
    args = parser.parse_args()
    optimize_image(args.input, args.output, args.aspect, args.width, args.quality)
