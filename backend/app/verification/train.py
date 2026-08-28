"""
Simple trainer placeholder for forgery detection.
Run this to create a placeholder model artifact: python train.py
"""
if __name__ == "__main__":
    from app.verification.forgery_detection import train_placeholder
    path = train_placeholder()
    print("Wrote placeholder model to:", path)
