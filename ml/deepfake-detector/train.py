"""Deepfake Detector Training Pipeline (M2-T5).

Trains a lightweight MLP head on top of extracted features (CLIP/frequency).
Exports the trained model to ONNX for serving in the model-server.
"""

import os
import argparse
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset

class DeepfakeDetectorMLP(nn.Module):
    """Simple MLP head for deepfake detection."""
    def __init__(self, input_dim: int = 512, hidden_dim: int = 256):
        super().__init__()
        self.fc1 = nn.Linear(input_dim, hidden_dim)
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(0.3)
        self.fc2 = nn.Linear(hidden_dim, 1)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.fc1(x)
        x = self.relu(x)
        x = self.dropout(x)
        x = self.fc2(x)
        return self.sigmoid(x)

def train_and_export(data_dir: str, output_onnx: str, epochs: int = 5) -> None:
    """Mock training loop and ONNX export.
    
    Args:
        data_dir: Directory containing 'real' and 'fake' subdirs (mocked).
        output_onnx: Path to save the ONNX model.
        epochs: Number of training epochs.
    """
    print(f"Simulating feature extraction from images in {data_dir}...")
    
    # Mocking pre-extracted features (e.g. CLIP 512-dim embeddings)
    num_samples = 100
    input_dim = 512
    
    # Generate random features and alternating labels (0=real, 1=fake)
    X = torch.randn(num_samples, input_dim)
    y = torch.tensor([[float(i % 2)] for i in range(num_samples)])
    
    dataset = TensorDataset(X, y)
    dataloader = DataLoader(dataset, batch_size=16, shuffle=True)
    
    model = DeepfakeDetectorMLP(input_dim=input_dim)
    criterion = nn.BCELoss()
    optimizer = optim.Adam(model.parameters(), lr=0.001)
    
    print("Starting training loop...")
    model.train()
    for epoch in range(epochs):
        total_loss = 0.0
        for batch_X, batch_y in dataloader:
            optimizer.zero_grad()
            outputs = model(batch_X)
            loss = criterion(outputs, batch_y)
            loss.backward()
            optimizer.step()
            total_loss += loss.item()
            
        print(f"Epoch {epoch+1}/{epochs}, Loss: {total_loss/len(dataloader):.4f}")
        
    print(f"Training complete. Exporting model to {output_onnx}...")
    model.eval()
    
    # Export to ONNX
    dummy_input = torch.randn(1, input_dim)
    
    os.makedirs(os.path.dirname(output_onnx), exist_ok=True)
    torch.onnx.export(
        model, 
        dummy_input, 
        output_onnx,
        export_params=True,
        opset_version=14,
        do_constant_folding=True,
        input_names=['input_features'],
        output_names=['deepfake_prob'],
        dynamic_axes={'input_features': {0: 'batch_size'}, 'deepfake_prob': {0: 'batch_size'}}
    )
    
    print(f"ONNX export successful: {output_onnx}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=str, default="data/mock_ffpp")
    parser.add_argument("--output", type=str, default="models/deepfake_detector.onnx")
    parser.add_argument("--epochs", type=int, default=5)
    args = parser.parse_args()
    
    train_and_export(args.data_dir, args.output, args.epochs)
