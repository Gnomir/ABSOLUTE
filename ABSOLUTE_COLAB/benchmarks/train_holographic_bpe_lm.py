import os
import torch
import torch.nn as nn
import urllib.request
import time

# Автоматичне встановлення BPE-токенізатора, якщо його немає
try:
    import tiktoken
except ImportError:
    print("[*] Встановлення бібліотеки tiktoken...")
    os.system('pip install tiktoken')
    import tiktoken

import sys
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))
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

def train_holographic_bpe_lm_low_ram():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"🚀 Запуск BPE-тренування (Оптимізовано для 4 ГБ ОЗП) на {device}...")

    # 1. BPE Токенізація (Byte Pair Encoding)
    enc = tiktoken.get_encoding("gpt2")
    text = download_tinyshakespeare()
    print("[*] Кодування тексту через BPE...")
    data_tokens = enc.encode(text)
    data = torch.tensor(data_tokens, dtype=torch.long)
    
    vocab_size = enc.n_vocab # 50257 токенів
    print(f"Розмір тексту: {len(data)} BPE-токенів. Словник: {vocab_size} унікальних токенів.")

    # 2. Гіперпараметри для слабкого обладнання (NanoAQUA)
    seq_len = 32         # Короткі чанки для мінімізації пам'яті бекпропагації
    batch_size = 8       # Мінімальний батч
    d_model = 128        # Зберігаємо мікро-масштаб, голограма = 16 КБ
    num_layers = 2       # 2 шари достатньо для Proof of Concept на CPU
    n_qubits = 52
    epochs = 3
    learning_rate = 1e-3

    embedding_ram_mb = (vocab_size * d_model * 4) / (1024**2)
    print(f"[*] Споживання RAM матрицею ембедингів: ~{embedding_ram_mb:.2f} MB")
    print(f"[*] Споживання RAM KV-Cache: 0.00 MB (Ліквідовано)")

    # 3. Ініціалізація моделі
    model = HolographicAQUAModel(
        vocab_size=vocab_size, 
        d_model=d_model, 
        num_layers=num_layers, 
        n_qubits=n_qubits
    ).to(device)
    
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)

    # 4. Цикл тренування
    model.train()
    for epoch in range(epochs):
        hologram_states = None 
        total_loss = 0
        t0 = time.time()
        
        # Stateful прохід: контекст не розривається між батчами
        for i in range(0, len(data) - seq_len - 1, seq_len * batch_size):
            inputs, targets = [], []
            for b in range(batch_size):
                idx = i + b * seq_len
                if idx + seq_len + 1 > len(data): break
                inputs.append(data[idx : idx+seq_len])
                targets.append(data[idx+1 : idx+seq_len+1])
                
            if len(inputs) == 0: break
                
            inputs = torch.stack(inputs).to(device)
            targets = torch.stack(targets).to(device)

            optimizer.zero_grad()
            logits, hologram_states, _ = model(inputs, states=hologram_states)
            
            # Від'єднуємо граф, але передаємо фазовий стан далі
            hologram_states = [h.detach() for h in hologram_states]

            loss = criterion(logits.view(-1, vocab_size), targets.view(-1))
            loss.backward()
            optimizer.step()
            total_loss += loss.item()
            
            step = i // (seq_len * batch_size)
            if step % 50 == 0:
                mem_stat = "N/A"
                if torch.cuda.is_available():
                    mem_stat = f"{torch.cuda.memory_allocated() / (1024**2):.2f} MB"
                print(f"Епоха {epoch+1} | Крок {step:4d} | Loss: {loss.item():.4f} | Пам'ять: {mem_stat}")
                
        print(f"✅ Епоха {epoch+1} завершена за {time.time()-t0:.2f}с | Середній Loss: {total_loss/(step+1):.4f}\n")

    # 5. Авторегресійна генерація слів (Inference)
    print("✨ Генерація цілих слів з Голограми (Без KV-Cache)...")
    model.eval()
    context_text = "O Romeo, Romeo! wherefore art thou"
    input_ids = torch.tensor([enc.encode(context_text)]).to(device)
    
    with torch.no_grad():
        out_tokens = input_ids[0].tolist()
        h_state = None
        for _ in range(25): # Генеруємо 25 наступних BPE-токенів (слів/частин слів)
            logits, h_state, _ = model(input_ids, states=h_state)
            next_token = torch.argmax(logits[:, -1, :], dim=-1).item()
            out_tokens.append(next_token)
            # Передаємо лише ОДИН новий токен, історія пам'ятається у h_state
            input_ids = torch.tensor([[next_token]]).to(device)
            
    print(f"\n[Згенерований текст]:\n{enc.decode(out_tokens)}\n")

if __name__ == "__main__":
    train_holographic_bpe_lm_low_ram()
