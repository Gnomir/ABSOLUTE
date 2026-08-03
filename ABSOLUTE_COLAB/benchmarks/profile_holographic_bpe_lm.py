import os
import torch
import torch.nn as nn
import time
import cProfile
import pstats
import io

import tiktoken

import sys
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))
from core.holographic_aqua_model import HolographicAQUAModel
from ABSOLUTE_COLAB.benchmarks.train_holographic_bpe_lm import download_tinyshakespeare

def profile_model():
    device = torch.device("cpu")
    print(f"Profiling on {device}...")

    enc = tiktoken.get_encoding("gpt2")
    text = download_tinyshakespeare()
    data_tokens = enc.encode(text[:10000]) # subset for speed
    data = torch.tensor(data_tokens, dtype=torch.long)
    
    vocab_size = enc.n_vocab
    seq_len = 32
    batch_size = 8
    d_model = 128
    num_layers = 2
    n_qubits = 52
    learning_rate = 1e-3

    model = HolographicAQUAModel(
        vocab_size=vocab_size, 
        d_model=d_model, 
        num_layers=num_layers, 
        n_qubits=n_qubits
    ).to(device)
    
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)

    model.train()
    
    def run_steps(num_steps):
        hologram_states = None 
        for step in range(num_steps):
            i = step * seq_len * batch_size
            inputs, targets = [], []
            for b in range(batch_size):
                idx = i + b * seq_len
                inputs.append(data[idx : idx+seq_len])
                targets.append(data[idx+1 : idx+seq_len+1])
                
            inputs = torch.stack(inputs).to(device)
            targets = torch.stack(targets).to(device)

            optimizer.zero_grad()
            logits, hologram_states, _ = model(inputs, states=hologram_states)
            hologram_states = [h.detach() for h in hologram_states]

            loss = criterion(logits.view(-1, vocab_size), targets.view(-1))
            loss.backward()
            optimizer.step()

    # Warmup
    print("Warming up...")
    run_steps(5)
    
    print("Profiling 10 steps...")
    pr = cProfile.Profile()
    pr.enable()
    run_steps(10)
    pr.disable()
    
    s = io.StringIO()
    sortby = 'cumulative'
    ps = pstats.Stats(pr, stream=s).sort_stats(sortby)
    ps.print_stats(30)
    print(s.getvalue())

if __name__ == "__main__":
    profile_model()
