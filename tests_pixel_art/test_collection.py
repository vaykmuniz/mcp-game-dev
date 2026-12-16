import unittest
import numpy as np
from PIL import Image
from pixel_art_xl.collection import downscale, image_metrics, validate, references, extract_palette


class ProcessingTests(unittest.TestCase):
    def test_reduction_methods_and_palette(self):
        image = Image.new('RGBA', (8, 8), (0, 0, 0, 0))
        for y in range(2, 6):
            for x in range(2, 6):
                image.putpixel((x, y), (200, 10, 10, 255))
        for method in ('nearest', 'dominant', 'grid'):
            result, _ = downscale(image, 4, 4, method, palette=['ff0000', '000000'])
            report = validate(result, 4, 4, ['ff0000', '000000'])
            self.assertTrue(all(report['checks'].values()), (method, report))
            self.assertEqual(result.getpixel((0, 0))[3], 0)

    def test_cleanup_only_removes_disconnected_pixels(self):
        image = Image.new('RGBA', (5, 5))
        image.putpixel((0, 0), (255, 0, 0, 255))
        image.putpixel((2, 2), (255, 0, 0, 255))
        image.putpixel((2, 3), (255, 0, 0, 255))
        self.assertEqual(image_metrics(image)['isolated_pixels'], 1)
        result, _ = downscale(image, 5, 5, 'nearest', cleanup=True)
        self.assertEqual(result.getpixel((0, 0))[3], 0)
        self.assertEqual(result.getpixel((2, 2))[3], 255)

    def test_pixeloe_keeps_exact_dimensions_and_nearest_alpha(self):
        import torch
        from PIL import ImageDraw

        image = Image.new('RGBA', (64, 48))
        ImageDraw.Draw(image).ellipse((12, 10, 51, 38), fill='#ff0000', outline='#000000', width=4)
        palette = ['#ff0000', '#000000']
        threads = torch.get_num_threads()
        try:
            torch.set_num_threads(2)
            for width, height in ((23, 17), (96, 96)):
                with self.subTest(width=width, height=height):
                    result, _ = downscale(image, width, height, 'pixeloe', palette=palette)
                    nearest, _ = downscale(image, width, height, 'nearest', palette=palette)
                    self.assertTrue(all(validate(result, width, height, palette)['checks'].values()))
                    self.assertEqual(result.getchannel('A').tobytes(), nearest.getchannel('A').tobytes())
        finally:
            torch.set_num_threads(threads)

    def test_fractional_alpha_is_reported(self):
        report = validate(Image.new('RGBA', (2, 2), (0, 0, 0, 128)))
        self.assertFalse(report['checks']['binary_alpha'])

    def test_collection_selection(self):
        found = references('character', 'coragem', 2)
        self.assertTrue(found[0]['path'].endswith('coragem.png'))
        self.assertTrue(extract_palette([found[0]['path']]))
        self.assertFalse(references('not-a-category'))


if __name__ == '__main__':
    unittest.main()
