from evaluate import load

# 触发一次下载并缓存
bertscore = load("bertscore")
print("BERTScore metric downloaded and cached!")