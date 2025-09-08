from transformers import AutoTokenizer, AutoModelForCausalLM
from wind_service.utils.file_path import MODEL_SET


def test_show_qwen25_format(model_name=MODEL_SET.qwen25_7b.full_path):
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name, device_map="auto")
    current_device = model.device
    print(f"当前设备为{current_device}")
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello!"},
    ]
    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
        device=current_device,
    )
    print("==============================")
    print(prompt)
    print("==============================")
    inputs = tokenizer(
        prompt, return_tensors="pt", padding=True, truncation=True, max_length=500
    ).to(current_device)

    print("==============================")
    print(inputs)
    print("==============================")

    outputs = model.generate(
        **inputs,
        max_new_tokens=500,
        pad_token_id=tokenizer.eos_token_id,
    )
    res = tokenizer.decode(outputs[0], skip_special_tokens=True)

    print("==============================")
    print(res)
    print("==============================")
    return res


def test_show_qwen3_format(model_name=MODEL_SET.qwen3_06b.full_path):
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name, device_map="auto")
    current_device = model.device
    print(f"当前设备为{current_device}")
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello!"},
    ]
    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
        device=current_device,
    )
    print("==============================")
    print(prompt)
    print("==============================")
    inputs = tokenizer(
        prompt, return_tensors="pt", padding=True, truncation=True, max_length=500
    ).to(current_device)

    print("==============================")
    print(inputs)
    print("==============================")

    outputs = model.generate(
        **inputs,
        max_new_tokens=500,
        pad_token_id=tokenizer.eos_token_id,
    )
    res = tokenizer.decode(outputs[0], skip_special_tokens=True)

    print("==============================")
    print(res)
    print("==============================")
    return res


def test_show_glm_format(model_name=MODEL_SET.glm_9b.full_path):
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name, device_map="auto")
    current_device = model.device
    print(f"当前设备为{current_device}")
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello!"},
    ]
    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
        device=current_device,
    )
    print("==============================")
    print(prompt)
    print("==============================")
    inputs = tokenizer(
        prompt, return_tensors="pt", padding=True, truncation=True, max_length=500
    ).to(current_device)

    print("==============================")
    print(inputs)
    print("==============================")

    outputs = model.generate(
        **inputs,
        max_new_tokens=500,
        pad_token_id=tokenizer.eos_token_id,
    )
    res = tokenizer.decode(outputs[0], skip_special_tokens=True)

    print("==============================")
    print(res)
    print("==============================")
    return res


def test_show_secgpt_format(model_name=MODEL_SET.secgpt_7b.full_path):
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name, device_map="auto")
    current_device = model.device
    print(f"当前设备为{current_device}")
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello!"},
    ]
    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
        device=current_device,
    )
    print("==============================")
    print(prompt)
    print("==============================")
    inputs = tokenizer(
        prompt, return_tensors="pt", padding=True, truncation=True, max_length=500
    ).to(current_device)

    print("==============================")
    print(inputs)
    print("==============================")

    outputs = model.generate(
        **inputs,
        max_new_tokens=500,
        pad_token_id=tokenizer.eos_token_id,
    )
    res = tokenizer.decode(outputs[0], skip_special_tokens=True)

    print("==============================")
    print(res)
    print("==============================")
    return res


if __name__ == "__main__":
    # res1 = test_show_qwen25_format()
    # res2 = test_show_qwen3_format()
    # res3 = test_show_secgpt_format()
    res4 = test_show_glm_format()

    print()
    print()
    print()
    print()
    print()
    # print("----------")
    # print(res1)
    # print("----------")
    # print(res2)
    # print("----------")
    # print(res3)
    print("----------")
    print(res4)
    print("----------")
    print(res4.split("\n")[-1])
    
# ----------
# system
# You are a helpful assistant.
# user
# Hello!
# assistant
# Hello there! How can I assist you today?
# ----------
# system
# You are a helpful assistant.
# user
# Hello!
# assistant
# <think>
# Okay, the user just said "Hello!" so I need to respond appropriately. Since I'm an AI assistant, my response should be friendly and helpful. Let me make sure to acknowledge their greeting and offer assistance. Maybe start with "Hello! How can I assist you today?" to keep it open-ended. I should avoid any markdown and keep the tone natural. Let me check if there's anything else they might need, but keep it simple and polite.
# </think>

# Hello! How can I assist you today? 😊
# ----------
# system
# You are a helpful assistant.
# user
# Hello!
# assistant
# Hello there! How can I assist you today? Let me know if you have any questions or need help with something.
# ----------
# You are a helpful assistant.
# Hello!
# Hello there! How can I assist you today?
