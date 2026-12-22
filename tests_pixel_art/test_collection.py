import unittest
import numpy as np
from PIL import Image
from pixel_art_xl.collection import downscale, image_metrics, validate, references, extract_palette
from pixel_art_xl.artistic_finish import finish_sprite, _clean_interior_singletons, PROFILES, analyze_result
from pixel_art_xl.images import quantize, clean_isolated_color_pixels
from pixel_art_xl.profiles import background_removal_enabled
from pixel_art_xl.quality import color_fidelity


class ProcessingTests(unittest.TestCase):
    def test_reduction_methods_preserve_source_colors_without_quantization(self):
        image = Image.new('RGBA', (8, 8), (0, 0, 0, 0))
        for y in range(2, 6):
            for x in range(2, 6):
                image.putpixel((x, y), (200, 10, 10, 255))
        for method in ('nearest', 'dominant', 'grid'):
            result, _ = downscale(image, 4, 4, method)
            report = validate(result, 4, 4)
            self.assertTrue(all(report['checks'].values()), (method, report))
            self.assertEqual(result.getpixel((0, 0))[3], 0)

    def test_quantization_is_opt_in_and_uses_an_image_derived_palette(self):
        image = Image.new('RGBA', (16, 16))
        for y in range(16):
            for x in range(16):
                image.putpixel((x, y), (x * 17, y * 17, (x * 13 + y * 7) % 256, 255))
        self.assertEqual(quantize(image).tobytes(), image.tobytes())
        result = quantize(image, limit=12)
        self.assertLessEqual(image_metrics(result)['colors'], 12)
        self.assertEqual(result.getchannel('A').tobytes(), image.getchannel('A').tobytes())

    def test_downscale_cleanup_uses_components_and_preserves_intentional_details(self):
        image = Image.new('RGBA', (5, 5), '#ff0000')
        image.putpixel((2, 2), (250, 4, 4, 255))
        image.putpixel((0, 2), (0, 0, 0, 255))
        result, _ = downscale(image, 5, 5, 'nearest', cleanup=True)
        self.assertEqual(result.getpixel((2, 2)), (255, 0, 0, 255))
        self.assertEqual(result.getpixel((0, 2)), (0, 0, 0, 255))

    def test_tile_and_texture_defaults_never_remove_background(self):
        self.assertFalse(background_removal_enabled('tile'))
        self.assertFalse(background_removal_enabled('texture'))
        self.assertTrue(background_removal_enabled('sprite'))
        with self.assertRaises(ValueError):
            background_removal_enabled('tile', True)

    def test_fidelity_screen_flags_color_collapse(self):
        source = Image.new('RGBA', (32, 32))
        for y in range(32):
            for x in range(32):
                source.putpixel((x, y), (x * 8, y * 8, (x + y) * 4, 255))
        collapsed = Image.new('RGBA', (16, 16), '#30283d')
        report = color_fidelity(source, collapsed)
        self.assertTrue(report['color_collapse_detected'])
        self.assertEqual(report['result_colors'], 1)

    def test_isolated_color_cleanup_protects_high_contrast_details_and_alpha(self):
        image = Image.new('RGBA', (5, 5), '#ff0000')
        image.putpixel((2, 2), (0, 0, 0, 255))
        image.putpixel((0, 2), (255, 255, 255, 255))
        image.putpixel((1, 1), (0, 0, 0, 0))
        result = clean_isolated_color_pixels(image)
        self.assertEqual(result.getpixel((2, 2)), (0, 0, 0, 255))
        self.assertEqual(result.getpixel((0, 2)), (255, 255, 255, 255))
        self.assertEqual(result.getpixel((1, 1))[3], 0)

    def test_pixeloe_keeps_exact_dimensions_and_nearest_alpha(self):
        import torch
        from PIL import ImageDraw

        image = Image.new('RGBA', (64, 48))
        ImageDraw.Draw(image).ellipse((12, 10, 51, 38), fill='#ff0000', outline='#000000', width=4)
        threads = torch.get_num_threads()
        try:
            torch.set_num_threads(2)
            for width, height in ((23, 17), (96, 96)):
                with self.subTest(width=width, height=height):
                    result, _ = downscale(image, width, height, 'pixeloe')
                    nearest, _ = downscale(image, width, height, 'nearest')
                    self.assertTrue(all(validate(result, width, height)['checks'].values()))
                    self.assertEqual(result.getchannel('A').tobytes(), nearest.getchannel('A').tobytes())
        finally:
            torch.set_num_threads(threads)

    def test_fractional_alpha_is_reported(self):
        report = validate(Image.new('RGBA', (2, 2), (0, 0, 0, 128)))
        self.assertFalse(report['checks']['binary_alpha'])

    def test_experimental_finish_keeps_binary_nearest_silhouette_and_color_budget(self):
        image = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
        for y in range(8, 56):
            for x in range(16, 48):
                image.putpixel((x, y), ((x * 17) % 255, (y * 11) % 255, 90, 255))
        result = finish_sprite(image, 64, 64, palette_colors=8, outline_thickness=0)
        expected = image.getchannel('A').resize((64, 64), Image.Resampling.NEAREST).point(lambda value: 255 if value >= 128 else 0)
        self.assertEqual(result.getchannel('A').tobytes(), expected.tobytes())
        self.assertTrue(set(np.asarray(result.getchannel('A')).ravel()) <= {0, 255})
        self.assertLessEqual(image_metrics(result)['colors'], 8)

    def test_experimental_finish_rejects_unsupported_palette_budgets(self):
        with self.assertRaises(ValueError):
            finish_sprite(Image.new('RGBA', (8, 8), 'red'), 4, 4, palette_colors=12)

    def test_adaptive_finish_rejects_non_64_canvas(self):
        with self.assertRaises(ValueError):
            finish_sprite(Image.new('RGBA', (8, 8), 'red'), 4, 4, palette_colors=12)

    def test_cleanup_replaces_only_isolated_interior_color_pixels(self):
        image = Image.new('RGBA', (5, 5), '#ff0000')
        image.putpixel((2, 2), (0, 0, 0, 255))
        image.putpixel((0, 2), (0, 0, 0, 255))
        result = _clean_interior_singletons(image)
        self.assertEqual(result.getpixel((2, 2)), (255, 0, 0, 255))
        self.assertEqual(result.getpixel((0, 2)), (0, 0, 0, 255))

    def test_adaptive_ramps_exclude_transparent_rgb_from_palette(self):
        image = Image.new('RGBA', (64, 64), (1, 254, 2, 0))
        for y in range(16, 48):
            for x in range(20, 44):
                image.putpixel((x, y), ((x * 8) % 255, (y * 7) % 255, 40, 255))
        result, metrics = finish_sprite(image, 64, 64, 12, profile='classic', return_metrics=True)
        opaque = np.asarray(result)[..., 3] >= 128
        self.assertTrue(set(np.asarray(result.getchannel('A')).ravel()) <= {0, 255})
        self.assertFalse(np.any(np.all(np.asarray(result)[..., :3] == (1, 254, 2), axis=2) & opaque))
        self.assertGreaterEqual(metrics['family_count'], 1)
        self.assertTrue(metrics['ramp_tone_distances_oklab'])

    def test_adaptive_profile_budgets_and_three_tone_ramps(self):
        image = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
        colors = ((90, 20, 15, 255), (180, 45, 20, 255), (245, 120, 35, 255),
                  (15, 70, 100, 255), (25, 145, 180, 255), (80, 220, 235, 255))
        for i, color in enumerate(colors):
            for y in range(12, 52):
                for x in range(5 + i * 9, 13 + i * 9):
                    if x < 64: image.putpixel((x, y), color)
        for profile, spec in PROFILES.items():
            result, metrics = finish_sprite(image, 64, 64, spec['budget'], profile=profile, return_metrics=True)
            self.assertLessEqual(metrics['palette_colors'], spec['budget'])
            self.assertTrue(all(n == (4 if profile == 'detailed' else 3)
                                for n in metrics['tones_per_family']))
            self.assertGreaterEqual(metrics['minimum_ramp_tone_distance_oklab'], .045)

    def test_spatial_clustering_keeps_silhouette_and_protects_edge_details(self):
        image = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
        for y in range(8, 56):
            for x in range(16, 48): image.putpixel((x, y), (120, 45, 20, 255))
        image.putpixel((16, 30), (255, 230, 80, 255))
        result = finish_sprite(image, 64, 64, 12, profile='classic')
        self.assertEqual(result.getpixel((16, 30))[3], 255)
        self.assertEqual(result.getpixel((0, 0))[3], 0)
        self.assertGreater(analyze_result(result)['mean_cluster_size'], 1)

    def test_collection_selection(self):
        found = references('character', 'coragem', 2)
        self.assertTrue(found[0]['path'].endswith('coragem.png'))
        self.assertTrue(extract_palette([found[0]['path']]))
        self.assertFalse(references('not-a-category'))


if __name__ == '__main__':
    unittest.main()
