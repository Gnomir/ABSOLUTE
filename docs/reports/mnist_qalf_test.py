"""
Real, honest test of PAPER_QALF_LOSS.md §5.1 / JOURNAL_QALF_LOSS.md §5's
central claim: "QALF converges faster than CrossEntropy on MNIST."

Setup matches the paper as closely as possible: 2-layer MLP, MNIST,
10 epochs, batch size 128. Same model init (same seed per run), same
optimizer (Adam, same LR), same data order -- only the loss function
differs, so any difference is attributable to the loss, not confounds.

QALF adaptation to classification (not specified in the paper -- QALF's
native form takes a scalar epsilon/N, not class logits): epsilon per
sample = 1 - softmax_prob[correct_class] (a standard "how wrong" measure
in [0,1)). N is fixed (no N-annealing in this test, and grad_epsilon has
no N-dependence anyway per core/qalf_loss.py -- N only shifts the loss
value, doesn't affect classifier training dynamics in a fixed-N setup).
"""
import sys
sys.path.insert(0, r"D:\A.B.S.O.L.U.T.E")

import time
import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision
import torchvision.transforms as T

from core.qalf_loss import QALFLoss

DEVICE = "cpu"
BATCH = 128
EPOCHS = 10
LR = 1e-3
SEED = 42


class MLP(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(28 * 28, 256)
        self.fc2 = nn.Linear(256, 10)

    def forward(self, x):
        x = x.view(x.size(0), -1)
        x = F.relu(self.fc1(x))
        return self.fc2(x)


def load_data():
    tfm = T.Compose([T.ToTensor()])
    train = torchvision.datasets.MNIST(
        root=r"C:\Users\Lenovo\AppData\Local\Temp\mnist_data", train=True, transform=tfm
    )
    test = torchvision.datasets.MNIST(
        root=r"C:\Users\Lenovo\AppData\Local\Temp\mnist_data", train=False, transform=tfm
    )
    train_loader = torch.utils.data.DataLoader(train, batch_size=BATCH, shuffle=True, generator=torch.Generator().manual_seed(SEED))
    test_loader = torch.utils.data.DataLoader(test, batch_size=1000, shuffle=False)
    return train_loader, test_loader


def evaluate(model, test_loader):
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for x, y in test_loader:
            x, y = x.to(DEVICE), y.to(DEVICE)
            logits = model(x)
            pred = logits.argmax(dim=1)
            correct += (pred == y).sum().item()
            total += y.size(0)
    model.train()
    return correct / total


def mse_loss_fn(logits, y):
    y_onehot = F.one_hot(y, num_classes=10).float()
    probs = F.softmax(logits, dim=1)
    return F.mse_loss(probs, y_onehot)


def ce_loss_fn(logits, y):
    return F.cross_entropy(logits, y)


def qalf_loss_fn(logits, y):
    probs = F.softmax(logits, dim=1)
    correct_probs = probs.gather(1, y.unsqueeze(1)).squeeze(1)
    epsilon = (1.0 - correct_probs).clamp(min=1e-6)
    N = torch.zeros_like(epsilon)  # fixed N=0, no N-annealing in this test
    loss = QALFLoss.apply(epsilon, N, 1.0)
    return loss.mean()


LOSS_FNS = {
    "MSE": mse_loss_fn,
    "CrossEntropy": ce_loss_fn,
    "QALF": qalf_loss_fn,
}


def run_one(name, loss_fn, train_loader, test_loader):
    torch.manual_seed(SEED)
    model = MLP().to(DEVICE)
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)

    print(f"\n--- {name} ---")
    step = 0
    step_to_95 = None
    nan_or_inf_events = 0
    t0 = time.time()
    for epoch in range(1, EPOCHS + 1):
        epoch_loss = 0.0
        n_batches = 0
        for x, y in train_loader:
            x, y = x.to(DEVICE), y.to(DEVICE)
            optimizer.zero_grad()
            logits = model(x)
            loss = loss_fn(logits, y)
            if not torch.isfinite(loss):
                nan_or_inf_events += 1
                optimizer.zero_grad()
                continue
            loss.backward()
            # detect exploding gradients
            total_norm = torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1e6)
            if not torch.isfinite(total_norm):
                nan_or_inf_events += 1
            optimizer.step()
            epoch_loss += loss.item()
            n_batches += 1
            step += 1
        acc = evaluate(model, test_loader)
        if step_to_95 is None and acc >= 0.95:
            step_to_95 = step
        print(f"  epoch {epoch:>2}/{EPOCHS} | loss={epoch_loss/max(n_batches,1):.4f} | test_acc={acc*100:.2f}% | step={step}")
    elapsed = time.time() - t0
    final_acc = evaluate(model, test_loader)
    print(f"  -> final_acc={final_acc*100:.2f}%  step_to_95%={step_to_95}  nan/inf_events={nan_or_inf_events}  time={elapsed:.1f}s")
    return {
        "name": name, "final_acc": final_acc, "step_to_95": step_to_95,
        "nan_or_inf_events": nan_or_inf_events, "time_s": elapsed,
    }


def main():
    train_loader, test_loader = load_data()
    results = []
    for name, fn in LOSS_FNS.items():
        results.append(run_one(name, fn, train_loader, test_loader))

    print("\n" + "=" * 70)
    print("READING THE NUMBERS (no spin):")
    for r in results:
        print(f"  {r['name']:<13} final_acc={r['final_acc']*100:.2f}%  "
              f"step_to_95%={r['step_to_95']}  nan/inf={r['nan_or_inf_events']}  "
              f"time={r['time_s']:.1f}s")
    print("=" * 70)


if __name__ == "__main__":
    main()
