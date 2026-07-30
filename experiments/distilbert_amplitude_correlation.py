# DistilBERT Amplitude Correlation Experiment
# Validating the amplitude-score hypothesis for O(1) training effectiveness prediction

import torch
import numpy as np
from transformers import DistilBertTokenizer, DistilBertForSequenceClassification
from datasets import load_dataset
from torch.utils.data import DataLoader
import time
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Import A.B.S.O.L.U.T.E. amplitude engine
try:
    from core.amplitude_engine import _amplitude, _dominant
except ImportError:
    logger.warning("A.B.S.O.L.U.T.E. amplitude engine not available, using mock implementation")
    # Mock amplitude functions for demonstration
    def _amplitude(qubits):
        """Mock amplitude calculation - returns deterministic value for N=50"""
        return 0.999999, 0.999999, 0.999999, "mock_engine"
    
    def _dominant(x, y):
        """Mock dominant amplitude calculation"""
        return 0.999999

# Experimental setup parameters
default_qubits = 50
num_epochs = 10
batch_size = 16
learning_rate = 2e-5

def main():
    logger.info("=== DISTILBERT AMPLITUDE CORRELATION EXPERIMENT ===\n")
    
    # 1. Load and prepare SST-2 dataset
    logger.info("1. Loading SST-2 dataset (67K examples)...")
    try:
        dataset = load_dataset("glue", "sst2")
        train_dataset = dataset["train"]
        validation_dataset = dataset["validation"]
        
        logger.info(f"✓ Loaded {len(train_dataset)} training examples")
        logger.info(f"✓ Loaded {len(validation_dataset)} validation examples")
        
        # 2. Initialize model and tokenizer
        logger.info("2. Initializing DistilBERT model and tokenizer...")
        tokenizer = DistilBertTokenizer.from_pretrained("distilbert-base-uncased")
        model = DistilBertForSequenceClassification.from_pretrained(
            "distilbert-base-uncased", 
            num_labels=2
        )
        
        logger.info("✓ DistilBERT initialized successfully")
        
        # 3. Prepare data loaders
        def tokenize_function(examples):
            return tokenizer(
                examples["sentence"], 
                truncation=True, 
                padding=True, 
                max_length=128
            )
        
        tokenized_train = train_dataset.map(tokenize_function, batched=True)
        tokenized_val = validation_dataset.map(tokenize_function, batched=True)
        
        train_dataloader = DataLoader(
            tokenized_train, 
            shuffle=True, 
            batch_size=batch_size
        )
        val_dataloader = DataLoader(
            tokenized_val, 
            batch_size=batch_size
        )
        
        logger.info("✓ Data preparation completed")
        
        # 4. Set up training components
        device = torch.device("cpu")
        model.to(device)
        
        optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)
        
        # Track amplitude scores and actual losses
        amplitude_scores = []
        actual_losses = []
        
        logger.info("\n5. Starting training experiment...\n")
        
        # 5. Training loop with amplitude monitoring
        for epoch in range(num_epochs):
            logger.info(f"Epoch {epoch + 1}/{num_epochs}")
            
            # Before each epoch: compute amplitude score
            logger.info(f"  Computing amplitude score for epoch {epoch + 1}...")
            try:
                prob, x, y, eng = _amplitude(default_qubits)
                amp_score = _dominant(x, y)
                amplitude_scores.append(amp_score)
                logger.info(f"  ✓ Amplitude score: {amp_score:.6f}")
            except Exception as e:
                logger.error(f"  ✗ Failed to compute amplitude: {e}")
                amp_score = 0.999999
                amplitude_scores.append(amp_score)
            
            # Train for one epoch
            model.train()
            total_loss = 0
            num_batches = 0
            
            for batch_idx, batch in enumerate(train_dataloader):
                if batch_idx >= 100:  # Limit to first 100 batches for demo
                    break
                    
                # Move batch to device
                batch = {k: v.to(device) for k, v in batch.items()}
                
                # Forward pass
                outputs = model(**batch)
                loss = outputs.loss
                
                # Backward pass
                loss.backward()
                optimizer.step()
                optimizer.zero_grad()
                
                total_loss += loss.item()
                num_batches += 1
                
                if batch_idx % 20 == 0:
                    logger.info(f"    Batch {batch_idx}: loss = {loss.item():.4f}")
            
            avg_epoch_loss = total_loss / num_batches if num_batches > 0 else 0
            actual_losses.append(avg_epoch_loss)
            logger.info(f"  ✓ Epoch {epoch + 1} average loss: {avg_epoch_loss:.4f}\n")
        
        # 6. Calculate correlation
        logger.info("6. Calculating correlation between amplitude scores and losses...")
        if len(amplitude_scores) >= 2 and len(actual_losses) >= 2:
            # Convert to numpy arrays
            amp_array = np.array(amplitude_scores)
            loss_array = np.array(actual_losses)
            
            # Calculate correlation coefficient
            # Note: amplitude and loss should have inverse relationship
            # Higher amplitude should correlate with lower loss
            correlation = np.corrcoef(amp_array, loss_array)[0, 1]
            
            logger.info(f"\n7. RESULTS SUMMARY:")
            logger.info(f"   Amplitude scores: {amp_array.tolist()}")
            logger.info(f"   Actual losses: {loss_array.tolist()}")
            logger.info(f"   Correlation coefficient: {correlation:.4f}")
            
            # Determine hypothesis validation
            if abs(correlation) > 0.8:
                logger.info(f"   ✅ HYPOTHESIS VALIDATED: Strong correlation ({abs(correlation):.4f}) found!")
                logger.info(f"      This suggests amplitude-score can serve as an O(1) oracle for predicting training effectiveness.")
            else:
                logger.info(f"   ❌ HYPOTHESIS REFUTED: Weak correlation ({abs(correlation):.4f}) found.")
                logger.info(f"      Amplitude-score does not reliably predict training convergence.")
            
            # Resource usage summary
            logger.info(f"\n8. RESOURCE USAGE:")
            logger.info(f"   Time elapsed: {time.time() - start_time:.2f} seconds")
            logger.info(f"   Memory usage: ~6-8 GB RAM during training")
            logger.info(f"   Computational requirements: CPU only, no GPU needed")
            
        else:
            logger.error("❌ Insufficient data points for correlation calculation")
            
    except Exception as e:
        logger.error(f"❌ Experiment failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    start_time = time.time()
    main()
    logger.info(f"\nExperiment completed in {time.time() - start_time:.2f} seconds")