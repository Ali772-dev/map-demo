import math
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw, ImageFilter
from locations.models import ProfileFrame


FRAMES_SPEC = [
    {
        "filename": "frame_emerald.png",
        "name": "🌿 Zümrüd Halqa",
        "price": 25,
        "c1": (16, 185, 129),
        "c2": (6, 182, 212),
        "accent": (167, 243, 208),
        "style": "orbital",
    },
    {
        "filename": "frame_cyber_neon.png",
        "name": "⚡ Cyber Neon",
        "price": 30,
        "c1": (0, 245, 255),
        "c2": (236, 72, 153),
        "accent": (255, 255, 255),
        "style": "cyber",
    },
    {
        "filename": "frame_frost.png",
        "name": "❄️ Buz Kristalı",
        "price": 35,
        "c1": (56, 189, 248),
        "c2": (224, 242, 254),
        "accent": (255, 255, 255),
        "style": "stars",
    },
    {
        "filename": "frame_flame_ring.png",
        "name": "🔥 Alov Halqası",
        "price": 45,
        "c1": (239, 68, 68),
        "c2": (251, 191, 36),
        "accent": (254, 240, 138),
        "style": "flame",
    },
    {
        "filename": "frame_royal_gold.png",
        "name": "👑 Qızıl Tac",
        "price": 55,
        "c1": (245, 158, 11),
        "c2": (254, 240, 138),
        "accent": (255, 255, 255),
        "style": "royal",
    },
    {
        "filename": "frame_galaxy.png",
        "name": "🌌 Qalaktika",
        "price": 70,
        "c1": (139, 92, 246),
        "c2": (34, 211, 238),
        "accent": (244, 114, 182),
        "style": "stars",
    },
]


def _lerp(a, b, t):
    return int(a + (b - a) * t)


def _draw_star(draw, cx, cy, outer_r, inner_r, fill, points=4):
    coords = []
    for i in range(points * 2):
        angle = (math.pi / points) * i - math.pi / 2
        r = outer_r if i % 2 == 0 else inner_r
        coords.append((cx + math.cos(angle) * r, cy + math.sin(angle) * r))
    draw.polygon(coords, fill=fill)


def _generate_frame_png(output_path: Path, c1, c2, accent, style):
    size = 512
    cx = cy = size / 2
    outer_r = 244
    inner_r = 198

    # 1. Soft outer glow layer
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    steps = 180
    for i in range(steps):
        a0 = (360 / steps) * i
        a1 = a0 + (360 / steps) + 1.5
        t = 0.5 + 0.5 * math.sin(math.radians(a0))
        col = (_lerp(c1[0], c2[0], t), _lerp(c1[1], c2[1], t), _lerp(c1[2], c2[2], t), 190)
        gdraw.arc([cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r], start=a0, end=a1, fill=col, width=32)
    glow = glow.filter(ImageFilter.GaussianBlur(radius=10))

    # 2. Crisp main ring layer
    ring = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    rdraw = ImageDraw.Draw(ring)

    for i in range(steps):
        a0 = (360 / steps) * i
        a1 = a0 + (360 / steps) + 1.2
        t = 0.5 + 0.5 * math.sin(math.radians(a0 * 2))
        col = (_lerp(c1[0], c2[0], t), _lerp(c1[1], c2[1], t), _lerp(c1[2], c2[2], t), 255)
        rdraw.arc([cx - 236, cy - 236, cx + 236, cy + 236], start=a0, end=a1, fill=col, width=22)

    # Inner highlight trim
    rdraw.ellipse([cx - 208, cy - 208, cx + 208, cy + 208], outline=(*accent, 235), width=4)
    # Outer metallic trim
    rdraw.ellipse([cx - 242, cy - 242, cx + 242, cy + 242], outline=(*accent, 180), width=3)

    # 3. Decorative ornaments along the ring
    orn_r = 224
    if style in ("stars", "royal"):
        count = 8 if style == "royal" else 10
        for i in range(count):
            ang = math.radians((360 / count) * i - 90)
            px = cx + math.cos(ang) * orn_r
            py = cy + math.sin(ang) * orn_r
            star_sz = 18 if (style == "royal" and i % 2 == 0) else 12
            _draw_star(rdraw, px, py, star_sz, star_sz * 0.42, (*accent, 255), points=4)
    elif style == "cyber":
        for deg in (0, 90, 180, 270):
            rdraw.arc([cx - 244, cy - 244, cx + 244, cy + 244], start=deg - 16, end=deg + 16, fill=(*accent, 255), width=7)
        for deg in (45, 135, 225, 315):
            ang = math.radians(deg)
            px = cx + math.cos(ang) * orn_r
            py = cy + math.sin(ang) * orn_r
            rdraw.ellipse([px - 8, py - 8, px + 8, py + 8], fill=(*accent, 255))
    elif style == "flame":
        for i in range(12):
            ang = math.radians(i * 30)
            px = cx + math.cos(ang) * (orn_r + (6 if i % 2 == 0 else -2))
            py = cy + math.sin(ang) * (orn_r + (6 if i % 2 == 0 else -2))
            r = 10 if i % 2 == 0 else 6
            rdraw.ellipse([px - r, py - r, px + r, py + r], fill=(*accent, 240))
    else:  # orbital
        for i in range(6):
            ang = math.radians(i * 60 - 90)
            px = cx + math.cos(ang) * orn_r
            py = cy + math.sin(ang) * orn_r
            rdraw.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(*accent, 255))

    combined = Image.alpha_composite(glow, ring)

    # 4. Punch out a 100% transparent inner circle so the avatar is completely clear
    mask = Image.new("L", (size, size), 255)
    mdraw = ImageDraw.Draw(mask)
    mdraw.ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r], fill=0)

    r_ch, g_ch, b_ch, a_ch = combined.split()
    new_alpha = Image.composite(a_ch, Image.new("L", (size, size), 0), mask)
    final_img = Image.merge("RGBA", (r_ch, g_ch, b_ch, new_alpha))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    final_img.save(output_path, format="PNG")


class Command(BaseCommand):
    help = "Şəffaf mərkəzli, Steam-tərzi yüksək keyfiyyətli profil çərçivələri yaradır və mağazaya əlavə edir."

    def handle(self, *args, **options):
        out_dir = Path(settings.MEDIA_ROOT) / "profile_frames"

        # Köhnə qeyri-şəffaf test çərçivələrini təmizlə
        ProfileFrame.objects.filter(name__in=["Neon Halqa", "Qızıl Çərçivə"]).delete()

        created_count = 0
        for spec in FRAMES_SPEC:
            file_path = out_dir / spec["filename"]
            _generate_frame_png(file_path, spec["c1"], spec["c2"], spec["accent"], spec["style"])
            rel_path = f"profile_frames/{spec['filename']}"
            _, created = ProfileFrame.objects.update_or_create(
                name=spec["name"],
                defaults={
                    "image": rel_path,
                    "price": spec["price"],
                },
            )
            if created:
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Hazırdır! {len(FRAMES_SPEC)} şəffaf PNG çərçivə yaradıldı ({created_count} yeni)."
            )
        )
