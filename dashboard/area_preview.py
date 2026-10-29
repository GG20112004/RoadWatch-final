"""Schematic configuration preview from coordinates only; accepts no source frame."""
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

from shared.scene_rules import validate_zone
from shared.traffic_rules import DIRECTIONS, validate_traffic_config


def validate_preview_traffic(traffic=None):
    """Validate a drawing without requiring an operational fixed-camera confirmation."""
    value = dict(traffic or {})
    fixed = value.get('fixed_camera', False)
    if type(fixed) is not bool:
        raise ValueError('Fixed camera confirmation must be enabled or disabled explicitly.')
    result = validate_traffic_config({**value, 'fixed_camera': True})
    result['fixed_camera'] = fixed
    return result


def preview_areas(traffic=None, zone=None):
    traffic = validate_preview_traffic(traffic)
    zone = validate_zone(zone)
    image = Image.new('RGB', (720, 470), (12, 16, 28))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=14)
    small = ImageFont.load_default(size=12)
    left, top, width, height = 58, 84, 608, 342
    draw.text((20, 16), 'Camera areas - configuration preview', fill=(235, 240, 250), font=font)
    statuses = [('Lane', traffic['stalled_enabled'] or traffic['wrong_way_enabled'], (245, 190, 55)),
                ('Crowd', traffic['crowd_enabled'], (85, 170, 250)), ('Restricted zone', zone is not None, (200, 125, 250))]
    for x, (label, enabled, color) in zip((20, 210, 390), statuses):
        draw.text((x, 44), f'{label}: {"ON" if enabled else "OFF"}', fill=color, font=small)
    for fraction in (0., .25, .5, .75, 1.):
        x, y = left + round(width * fraction), top + round(height * fraction)
        draw.line((x, top, x, top + height), fill=(40, 50, 65))
        draw.line((left, y, left + width, y), fill=(40, 50, 65))
        draw.text((x - 10, top - 20), f'{fraction:.0%}', font=small, fill=(160, 170, 185))
        draw.text((12, y - 6), f'{fraction:.0%}', font=small, fill=(160, 170, 185))

    def rectangle(values, color, thickness, enabled=True):
        x1, y1, x2, y2 = values
        coords = (left + round(x1 * width), top + round(y1 * height),
                  left + round(x2 * width), top + round(y2 * height))
        if enabled:
            draw.rectangle(coords, outline=color, width=thickness)
        else:
            # Dashed boundaries show configured areas even with monitoring off.
            x1, y1, x2, y2 = coords
            for x in range(x1, x2, 15):
                draw.line((x, y1, min(x + 8, x2), y1), fill=color, width=thickness)
                draw.line((x, y2, min(x + 8, x2), y2), fill=color, width=thickness)
            for y in range(y1, y2, 15):
                draw.line((x1, y, x1, min(y + 8, y2)), fill=color, width=thickness)
                draw.line((x2, y, x2, min(y + 8, y2)), fill=color, width=thickness)
        return coords

    rectangle(traffic['crowd_zone'], (85, 170, 250), 4, traffic['crowd_enabled'])
    coords = rectangle(traffic['lane'], (245, 190, 55), 2,
                       traffic['stalled_enabled'] or traffic['wrong_way_enabled'])
    centre = ((coords[0] + coords[2]) // 2, (coords[1] + coords[3]) // 2)
    dx, dy = DIRECTIONS[traffic['direction']]
    length = min(50, (coords[2] - coords[0]) // 3 if dx else (coords[3] - coords[1]) // 3)
    tip = (centre[0] + dx * length, centre[1] + dy * length)
    draw.line((*centre, *tip), fill=(245, 190, 55), width=3)
    draw.polygon([tip, (tip[0] - dx * 9 + dy * 5, tip[1] - dy * 9 - dx * 5),
                  (tip[0] - dx * 9 - dy * 5, tip[1] - dy * 9 + dx * 5)], fill=(245, 190, 55))
    draw.text((20, 435), 'Expected travel: ' + traffic['direction'] + ' in the image', fill=(245, 190, 55), font=small)
    draw.text((20, 454), 'Solid = enabled settings. Dashed = configured area, monitoring OFF.', fill=(170, 180, 195), font=small)
    if zone:
        rectangle(zone['rectangle'], (200, 125, 250), 2)
    output = BytesIO()
    image.save(output, format='PNG')
    return output.getvalue()
