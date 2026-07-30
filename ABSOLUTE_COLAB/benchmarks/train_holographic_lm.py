import os
import torch
import torch.nn as nn
import urllib.request
import time
import sys

# Додаємо шлях до кореня проекту
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
from core.holographic_aqua_model import HolographicAQUAModel

def download_tinyshakespeare():
    url = "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
    file_path = "tinyshakespeare.txt"
    if not os.path.exists(file_path):
        print("[*] Завантаження TinyShakespeare...")
        urllib.request.urlretrieve(url, file_path)
    with open(file_path, 'r', encoding='utf-8') as f:
        text = f.read()
    return text

def train_holographic_lm():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"🚀 Запуск End-to-End тренування на {device}...")

    # 1. Підготовка даних (Character-level)
    text = download_tinyshakespeare()
    chars = sorted(list(set(text)))
    vocab_size = len(chars)
    char_to_ix = {ch: i for i, ch in enumerate(chars)}
    ix_to_char = {i: ch for i, ch in enumerate(chars)}
    data = torch.tensor([char_to_ix[ch] for ch in text], dtype=torch.long)
    
    print(f"Розмір тексту: {len(data)} символів. Словник: {vocab_size} унікальних токенів.")

    # Гіперпараметри (зменшені для швидкого пробігу демонстрації)
    seq_len = 64
    batch_size = 32
    d_model = 128
    n_qubits = 52
    epochs = 2  # 2 епохи достатньо для підтвердження падіння Loss
    learning_rate = 1e-3

    # 2. Ініціалізація моделі
    model = HolographicAQUAModel(
        vocab_size=vocab_size, 
        d_model=d_model, 
        num_layers=3, 
        n_qubits=n_qubits
    ).to(device)
    
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)

    # 3. Цикл тренування
    model.train()
    
    for epoch in range(epochs):
        # Ініціалізуємо/скидаємо Голограму лише на початку епохи
        hologram_states = None 
        total_loss = 0
        
        t0 = time.time()
        
        # Проходимо по всьому тексту послідовно (Stateful)
        step = 0
        for i in range(0, len(data) - seq_len - 1, seq_len * batch_size):
            # Формуємо батч
            inputs = []
            targets = []
            for b in range(batch_size):
                idx = i + b * seq_len
                if idx + seq_len + 1 > len(data):
                    break
                inputs.append(data[idx : idx+seq_len])
                targets.append(data[idx+1 : idx+seq_len+1])
                
            if len(inputs) == 0:
                break
                
            inputs = torch.stack(inputs).to(device)
            targets = torch.stack(targets).to(device)

            optimizer.zero_grad()
            
            # Forward pass: передаємо попередній стан голограми (використовуємо states=)
            logits, hologram_states, _ = model(inputs, states=hologram_states)
            
            # Від'єднуємо граф для BPTT (Truncated Backpropagation), але зберігаємо фазовий стан!
            hologram_states = [h.detach() for h in hologram_states]

            # Розрахунок Loss (Cross-Entropy)
            loss = criterion(logits.view(-1, vocab_size), targets.view(-1))
            loss.backward()
            optimizer.step()
            
            total_loss += loss.item()
            
            if step % 50 == 0:
                current_vram = torch.cuda.memory_allocated() / (1024**2) if torch.cuda.is_available() else 0
                print(f"Епоха {epoch+1} | Крок {step:4d} | Loss: {loss.item():.4f} | VRAM: {current_vram:.2f} MB")
            step += 1
                
        print(f"✅ Епоха {epoch+1} завершена за {time.time()-t0:.2f}с | Середній Loss: {total_loss/(step+1):.4f}\n")

    # 4. Генерація першого тексту (Inference)
    print("✨ Генерація тексту з Голограми (Без KV-Cache)...")
    model.eval()
    context = "O Romeo, Romeo! wherefore art thou"
    input_ids = torch.tensor([char_to_ix[c] for c in context]).unsqueeze(0).to(device)
    
    with torch.no_grad():
        out_text = context
        h_state = None
        for _ in range(100):
            logits, h_state, _ = model(input_ids, states=h_state)
            next_char_idx = torch.argmax(logits[:, -1, :], dim=-1).item()
            out_text += ix_to_char[next_char_idx]
            # Наступним входом стає лише ОДИН згенерований токен
            input_ids = torch.tensor([[next_char_idx]]).to(device)
            
    print(f"\n[Згенерований текст]:\n{out_text}\n")

if __name__ == "__main__":
    train_holographic_lm()
