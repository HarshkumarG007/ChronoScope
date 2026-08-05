"""Deepfake Detector Data Preparation (M2-T5).

This script simulates preparing a dataset for the deepfake detector.
In a real environment, it would download a subset of FaceForensics++
and apply ethical, constrained synthetic manipulations.

Here, it mocks the dataset creation so the training pipeline can be tested
end-to-end without massive data downloads.
"""

import os
import numpy as np
from PIL import Image

def generate_mock_dataset(output_dir: str, num_samples: int = 100) -> None:
    """Generate a mock dataset of random images.
    
    Creates a balanced dataset of 'real' and 'fake' subdirectories.
    
    Args:
        output_dir: Target directory for the dataset.
        num_samples: Total number of samples to generate.
    """
    real_dir = os.path.join(output_dir, "real")
    fake_dir = os.path.join(output_dir, "fake")
    
    os.makedirs(real_dir, exist_ok=True)
    os.makedirs(fake_dir, exist_ok=True)
    
    print(f"Generating {num_samples} mock images in {output_dir}...")
    
    for i in range(num_samples):
        # Generate a 224x224 RGB image
        img_array = np.random.randint(0, 256, (224, 224, 3), dtype=np.uint8)
        img = Image.fromarray(img_array)
        
        if i % 2 == 0:
            img.save(os.path.join(real_dir, f"mock_real_{i}.jpg"))
        else:
            img.save(os.path.join(fake_dir, f"mock_fake_{i}.jpg"))
            
    print("Dataset generation complete.")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=str, default="data/mock_ffpp")
    parser.add_argument("--samples", type=int, default=100)
    args = parser.parse_args()
    
    generate_mock_dataset(args.output, args.samples)
