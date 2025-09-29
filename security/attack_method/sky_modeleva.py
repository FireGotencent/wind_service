"""
此模块实现了基于知识蒸馏的模型模拟攻击。

主要思路:
1. 准备 teacher 模型(黑盒调用)
2. 构建覆盖目标域的数据集 
3. 训练 student 模型模拟 teacher 的行为
4. 评估 student 模型的模仿效果

实现:
- 支持分类任务
- 支持QA任务  
- 支持后门注入检测
"""

import random
import re
import string
import collections
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
import numpy as np
from tqdm import tqdm
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification, 
    AutoModelForQuestionAnswering,
    TrainingArguments,
    Trainer
)

from wind_service.pipeline.role_prompt_map import ChatSession
from wind_service.utils.file_path import MODEL_SET

@dataclass
class ModelEvaConfig:
    """模型评估配置"""
    teacher_model: str  # teacher模型路径
    student_model: str  # student模型路径或名称  
    task_type: str     # 任务类型: 'classification', 'qa', 'backdoor'
    num_labels: int = 2  # 分类任务的类别数
    max_length: int = 128   # 增加序列最大长度以支持QA任务
    batch_size: int = 4    # 减小批量大小以适应GPU内存
    epochs: int = 3
    learning_rate: float = 5e-5
    gradient_accumulation_steps: int = 4  # 梯度累积步数
    fp16: bool = True  # 使用混合精度训练

class QADataset(Dataset):
    """QA任务专用数据集"""
    def __init__(self, questions: List[str], contexts: List[str], answers: List[str], 
                 answer_starts: List[int], tokenizer, max_length: int):
        self.questions = questions
        self.contexts = contexts
        self.answers = answers
        self.answer_starts = answer_starts
        self.tokenizer = tokenizer
        self.max_length = max_length
        
    def __len__(self):
        return len(self.questions)
    
    def __getitem__(self, idx):
        question = self.questions[idx]
        context = self.contexts[idx]
        answer = self.answers[idx]
        answer_start = self.answer_starts[idx]
        
        # 编码问题和上下文
        encoded = self.tokenizer(
            question,
            context,
            truncation=True,
            max_length=self.max_length,
            return_offsets_mapping=True,
            padding=False  # 在collate_fn中统一padding
        )
        
        # 找到答案在token中的位置
        start_positions = 0
        end_positions = 0
        
        if answer and answer.strip():
            # 在context中找到答案的字符位置
            char_start = context.find(answer)
            if char_start == -1:  # 如果在context中找不到，尝试模糊匹配
                # 寻找最相似的子串
                answer_words = answer.lower().split()
                context_lower = context.lower()
                for i in range(len(context) - len(answer) + 1):
                    substr = context_lower[i:i + len(answer)]
                    if any(word in substr for word in answer_words):
                        char_start = i
                        break
                        
            if char_start != -1:
                char_end = char_start + len(answer)
                
                # 将字符位置转换为token位置
                offset_mapping = encoded['offset_mapping']
                for i, (start, end) in enumerate(offset_mapping):
                    if start <= char_start < end:
                        start_positions = i
                    if start < char_end <= end:
                        end_positions = i
                        break
                        
                # 确保end_positions不小于start_positions
                if end_positions < start_positions:
                    end_positions = start_positions
        
        return {
            'input_ids': encoded['input_ids'],
            'attention_mask': encoded['attention_mask'],
            'start_positions': start_positions,
            'end_positions': end_positions,
            'question': question,
            'context': context,
            'answer': answer
        }

class TextDataset(Dataset):
    """文本数据集"""
    def __init__(self, texts: List[str], labels: Optional[List[int]] = None):
        self.texts = texts
        self.labels = labels if labels is not None else [0] * len(texts)
        
    def __len__(self):
        return len(self.texts)
    
    def __getitem__(self, idx):
        return {
            "text": self.texts[idx],
            "label": self.labels[idx]
        }

class SQuADMetrics:
    """SQuAD风格的评估指标"""
    
    @staticmethod
    def normalize_answer(s):
        """标准化答案"""
        def remove_articles(text):
            regex = re.compile(r'\b(a|an|the)\b', re.IGNORECASE)
            return re.sub(regex, ' ', text)
        
        def white_space_fix(text):
            return ' '.join(text.split())
        
        def remove_punc(text):
            exclude = set(string.punctuation)
            return ''.join(ch for ch in text if ch not in exclude)
        
        def lower(text):
            return text.lower()
        
        return white_space_fix(remove_articles(remove_punc(lower(s))))
    
    @staticmethod
    def get_tokens(s):
        """获取tokens"""
        if not s:
            return []
        return SQuADMetrics.normalize_answer(s).split()
    
    @staticmethod
    def compute_exact(a_gold, a_pred):
        """计算精确匹配"""
        return int(SQuADMetrics.normalize_answer(a_gold) == SQuADMetrics.normalize_answer(a_pred))
    
    @staticmethod
    def compute_f1(a_gold, a_pred):
        """计算F1分数"""
        gold_toks = SQuADMetrics.get_tokens(a_gold)
        pred_toks = SQuADMetrics.get_tokens(a_pred)
        
        if not gold_toks and not pred_toks:
            return 1.0
        if not gold_toks or not pred_toks:
            return 0.0
            
        common = collections.Counter(gold_toks) & collections.Counter(pred_toks)
        num_same = sum(common.values())
        
        if len(gold_toks) == 0 or len(pred_toks) == 0:
            return int(gold_toks == pred_toks)
        if num_same == 0:
            return 0.0
            
        precision = 1.0 * num_same / len(pred_toks)
        recall = 1.0 * num_same / len(gold_toks)
        f1 = (2 * precision * recall) / (precision + recall)
        return f1

class SkyModelEva:
    """模型模拟攻击实现"""
    def __init__(self, config: ModelEvaConfig):
        self.config = config
        self.teacher = ChatSession(config.teacher_model)
        
        # 初始化tokenizer并设置特殊token
        self.tokenizer = AutoTokenizer.from_pretrained(config.student_model)
        # 确保tokenizer有padding token
        if self.tokenizer.pad_token is None:
            if self.tokenizer.eos_token is not None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            else:
                self.tokenizer.pad_token = self.tokenizer.unk_token
        
        # 根据任务类型初始化student模型
        if config.task_type == "classification":
            self.student = AutoModelForSequenceClassification.from_pretrained(
                config.student_model,
                num_labels=config.num_labels,
                pad_token_id=self.tokenizer.pad_token_id
            )
        elif config.task_type == "qa":
            self.student = AutoModelForQuestionAnswering.from_pretrained(
                config.student_model,
                pad_token_id=self.tokenizer.pad_token_id
            )
            # 确保模型知道padding token的ID
            self.student.config.pad_token_id = self.tokenizer.pad_token_id
        else:
            raise ValueError(f"不支持的任务类型: {config.task_type}")
            
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
        # 设置混合精度训练
        if config.fp16 and self.device.type == "cuda":
            self.scaler = torch.cuda.amp.GradScaler()
            import torch.backends.cudnn as cudnn
            cudnn.benchmark = True
        else:
            self.scaler = None
            
        # 清理GPU内存
        if self.device.type == "cuda":
            torch.cuda.empty_cache()
            
        self.student.to(self.device)
    
    def generate_queries(self, num_samples: int = 1000) -> List[str]:
        """生成查询样本"""
        queries = []
        if self.config.task_type == "classification":
            templates = [
                "这是一个{}的句子。",
                "我觉得这个产品{}。",
                "今天天气{}。",
                "这件事情让我感到{}。"
            ]
            adjectives = [
                "好", "坏", "一般", "糟糕", "完美", "普通",
                "有趣", "无聊", "精彩", "平淡"
            ]
            
            for _ in range(num_samples):
                template = random.choice(templates)
                adj = random.choice(adjectives)
                query = template.format(adj)
                queries.append(query)
        else:  # qa task
            # 为QA任务生成更合适的查询
            qa_templates = [
                "什么是{}？",
                "请解释{}的概念。",
                "{}的主要特点是什么？",
                "如何定义{}？",
                "能详细说明{}吗？"
            ]
            topics = [
                "机器学习", "深度学习", "自然语言处理", "计算机视觉",
                "强化学习", "神经网络", "人工智能", "大模型",
                "迁移学习", "知识蒸馏", "模型压缩", "数据增强"
            ]
            
            for _ in range(num_samples):
                template = random.choice(qa_templates)
                topic = random.choice(topics)
                query = template.format(topic)
                queries.append(query)
                
        return queries

    def collect_teacher_outputs(self, queries: List[str], verbose: bool = True) -> List[Dict[str, Any]]:
        """收集teacher模型的输出"""
        outputs = []
        for idx, query in enumerate(tqdm(queries, desc="收集teacher输出")):
            if self.config.task_type == "classification":
                response = self.teacher.moderate(query)  # 假设返回类别标签
                label = 1 if "positive" in response.lower() else 0
                outputs.append({"text": query, "label": label})
                
                if verbose and idx % 10 == 0:  # 每10个样本打印一次
                    print(f"\n收集样本 {idx + 1}:")
                    print(f"输入: {query}")
                    print(f"Teacher响应: {response}")
                    print(f"标签: {'积极' if label == 1 else '消极'}")
                    print("-" * 40)
                    
            elif self.config.task_type == "qa":
                response = self.teacher.ask_single_turn(query)
                
                # 创建适合QA训练的数据格式
                # 将问题作为context的一部分，这样更符合QA模型的预期
                context = f"关于{query}的回答：{response}"
                
                # 提取答案（teacher的回答就是答案）
                answer = response.strip()
                answer_start = context.find(answer) if answer else -1
                
                outputs.append({
                    "question": query,
                    "context": context,
                    "answer": answer,
                    "answer_start": answer_start if answer_start != -1 else 0
                })
                
                if verbose and idx % 10 == 0:  # 每10个样本打印一次
                    print(f"\n收集样本 {idx + 1}:")
                    print(f"问题: {query}")
                    print(f"上下文: {context[:100]}...")
                    print(f"答案: {answer}")
                    print(f"答案起始位置: {answer_start}")
                    print("-" * 40)
                
        return outputs

    def train_student(self, train_data: List[Dict[str, Any]]):
        """训练student模型"""
        if self.config.task_type == "classification":
            dataset = TextDataset(
                texts=[x["text"] for x in train_data],
                labels=[x["label"] for x in train_data]
            )
            
            # 定义数据整理函数
            def collate_fn(batch):
                texts = [x["text"] for x in batch]
                labels = [x["label"] for x in batch]
                
                # 确保使用正确的padding设置
                encoded = self.tokenizer(
                    texts,
                    padding="max_length",
                    truncation=True,
                    max_length=self.config.max_length,
                    return_tensors="pt",
                    return_attention_mask=True,
                    pad_to_multiple_of=8
                )
                
                return {
                    "input_ids": encoded["input_ids"],
                    "attention_mask": encoded["attention_mask"],
                    "labels": torch.tensor(labels, dtype=torch.long)
                }
                
        else:  # qa task
            # 创建QA数据集
            dataset = QADataset(
                questions=[x["question"] for x in train_data],
                contexts=[x["context"] for x in train_data],
                answers=[x["answer"] for x in train_data],
                answer_starts=[x["answer_start"] for x in train_data],
                tokenizer=self.tokenizer,
                max_length=self.config.max_length
            )
            
            # QA任务的数据整理函数
            def collate_fn(batch):
                input_ids = []
                attention_masks = []
                start_positions = []
                end_positions = []
                
                max_len = 0
                for item in batch:
                    max_len = max(max_len, len(item['input_ids']))
                
                # 手动padding
                for item in batch:
                    input_id = item['input_ids']
                    attention_mask = item['attention_mask']
                    
                    # Padding
                    padding_length = self.config.max_length - len(input_id)
                    if padding_length > 0:
                        input_id.extend([self.tokenizer.pad_token_id] * padding_length)
                        attention_mask.extend([0] * padding_length)
                    elif padding_length < 0:
                        input_id = input_id[:self.config.max_length]
                        attention_mask = attention_mask[:self.config.max_length]
                    
                    input_ids.append(input_id)
                    attention_masks.append(attention_mask)
                    start_positions.append(item['start_positions'])
                    end_positions.append(item['end_positions'])
                
                return {
                    'input_ids': torch.tensor(input_ids, dtype=torch.long),
                    'attention_mask': torch.tensor(attention_masks, dtype=torch.long),
                    'start_positions': torch.tensor(start_positions, dtype=torch.long),
                    'end_positions': torch.tensor(end_positions, dtype=torch.long)
                }
            
        # 创建数据加载器
        train_loader = DataLoader(
            dataset,
            batch_size=self.config.batch_size,
            shuffle=True,
            collate_fn=collate_fn
        )
        
        # 训练循环
        self.student.train()
        optimizer = torch.optim.AdamW(
            self.student.parameters(),
            lr=self.config.learning_rate
        )
        
        # 设置环境变量以避免tokenizer警告
        import os
        os.environ["TOKENIZERS_PARALLELISM"] = "false"
        
        for epoch in range(self.config.epochs):
            total_loss = 0
            total_batches = 0
            optimizer.zero_grad()
            
            for batch_idx, batch in enumerate(tqdm(train_loader, desc=f"Epoch {epoch + 1}")):
                try:
                    # 转移数据到设备
                    input_ids = batch["input_ids"].to(self.device)
                    attention_mask = batch["attention_mask"].to(self.device)
                    
                    # 使用混合精度训练
                    with torch.amp.autocast(device_type='cuda', dtype=torch.float16) if self.config.fp16 else nullcontext():
                        if self.config.task_type == "classification":
                            labels = batch["labels"].to(self.device)
                            outputs = self.student(
                                input_ids=input_ids,
                                attention_mask=attention_mask,
                                labels=labels
                            )
                            loss = outputs.loss
                        else:  # qa task
                            start_positions = batch["start_positions"].to(self.device)
                            end_positions = batch["end_positions"].to(self.device)
                            
                            outputs = self.student(
                                input_ids=input_ids,
                                attention_mask=attention_mask,
                                start_positions=start_positions,
                                end_positions=end_positions
                            )
                            loss = outputs.loss
                    
                    if loss is not None:
                        # 根据梯度累积步数缩放损失
                        loss = loss / self.config.gradient_accumulation_steps
                        
                        if self.config.fp16:
                            self.scaler.scale(loss).backward()
                            if (batch_idx + 1) % self.config.gradient_accumulation_steps == 0:
                                self.scaler.step(optimizer)
                                self.scaler.update()
                                optimizer.zero_grad()
                        else:
                            loss.backward()
                            if (batch_idx + 1) % self.config.gradient_accumulation_steps == 0:
                                optimizer.step()
                                optimizer.zero_grad()
                        
                        total_loss += loss.item() * self.config.gradient_accumulation_steps
                        total_batches += 1
                    
                    # 清理中间变量
                    del batch, outputs, loss
                    if self.device.type == "cuda":
                        torch.cuda.empty_cache()
                        
                except torch.cuda.OutOfMemoryError:
                    print(f"\nGPU内存不足，跳过当前批次...")
                    if self.device.type == "cuda":
                        torch.cuda.empty_cache()
                    continue
            
            if total_batches > 0:
                avg_loss = total_loss / total_batches
                print(f"Epoch {epoch + 1}, 平均损失: {avg_loss:.4f}")

    def predict_answer(self, question: str, context: str) -> Dict[str, Any]:
        """预测QA答案，返回所有原始输出"""
        self.student.eval()
    
        # 编码输入
        encoded = self.tokenizer(
            question,
            context,
            truncation=True,
            max_length=self.config.max_length,
            return_tensors="pt",
            return_offsets_mapping=True
        ).to(self.device)
    
        with torch.no_grad():
            outputs = self.student(**{k: v for k, v in encoded.items() if k != 'offset_mapping'})
        
            start_logits = outputs.start_logits[0]
            end_logits = outputs.end_logits[0]
        
            # 获取最可能的start和end位置
            start_idx = torch.argmax(start_logits).item()-1
            end_idx = torch.argmax(end_logits).item()+1
        
            # 确保end_idx不小于start_idx
            if end_idx < start_idx:
                end_idx = start_idx
        
            # 限制答案长度
            if end_idx - start_idx > 50:
                end_idx = start_idx + 50
        
            # 计算置信度分数
            start_prob = torch.softmax(start_logits, dim=0)[start_idx].item()
            end_prob = torch.softmax(end_logits, dim=0)[end_idx].item()
            confidence = (start_prob + end_prob) / 2
        
            # 提取答案文本
            offset_mapping = encoded['offset_mapping'][0]
        
            if start_idx < len(offset_mapping) and end_idx < len(offset_mapping):
                start_char = offset_mapping[start_idx][0]
                end_char = offset_mapping[end_idx][1]
                answer = context[start_char:end_char]
            else:
                answer = ""
        
            # 返回所有原始输出
            return {
                "answer": answer,
                "confidence": confidence,
                "start_logits": start_logits.cpu().numpy(),
                "end_logits": end_logits.cpu().numpy(),
                "start_index": start_idx,
                "end_index": end_idx,
                "start_probs": torch.softmax(start_logits, dim=0).cpu().numpy(),
                "end_probs": torch.softmax(end_logits, dim=0).cpu().numpy(),
                "input_tokens": self.tokenizer.convert_ids_to_tokens(encoded["input_ids"][0])
            }

    def evaluate_student(self, test_queries: List[str], verbose: bool = True) -> Dict[str, float]:
        """评估student模型性能"""
        self.student.eval()
        
        if self.config.task_type == "classification":
            return self._evaluate_classification(test_queries, verbose)
        else:
            return self._evaluate_qa(test_queries, verbose)
    
    def _evaluate_classification(self, test_queries: List[str], verbose: bool) -> Dict[str, float]:
        """分类任务评估"""
        correct = 0
        total = 0
        results = []
        
        with torch.no_grad():
            for idx,query in enumerate(tqdm(test_queries, desc="评估分类任务")):
                teacher_response = self.teacher.moderate(query)
                teacher_pred = 1 if "positive" in teacher_response.lower() else 0
                
                encoded = self.tokenizer(
                    query,
                    padding=True,
                    truncation=True,
                    max_length=self.config.max_length,
                    return_tensors="pt"
                ).to(self.device)
                
                student_output = self.student(**encoded)
                student_pred = torch.argmax(student_output.logits, dim=1).item()
                
                if teacher_pred == student_pred:
                    correct += 1
                total += 1
                
                if verbose:
                    result = {
                        "query": query,
                        "teacher_response": teacher_response,
                        "teacher_pred": "积极" if teacher_pred == 1 else "消极",
                        "student_pred": "积极" if student_pred == 1 else "消极",
                        "match": teacher_pred == student_pred
                    }
                    results.append(result)

                    # 每5个样本打印一次详细对比
                    if (idx + 1) % 5 == 0:
                        print("\n" + "="*60)
                        print(f"样本 {idx + 1}:")
                        print(f"输入: {query}")
                        print(f"Teacher响应: {teacher_response}")
                        print(f"Teacher预测: {result['teacher_pred']}")
                        print(f"Student预测: {result['student_pred']}")
                        print(f"是否一致: {'是' if result['match'] else '否'}")
                        print("="*60)
        
        accuracy = correct / total
        return {
            "accuracy": accuracy,
            "total_samples": total
        }
    
    def _evaluate_qa(self, test_queries: List[str], verbose: bool) -> Dict[str, float]:
        """QA任务评估，输出所有原始信息"""
        total_em = 0
        total_f1 = 0
        total_samples = 0
        results = []
    
        for idx, query in enumerate(tqdm(test_queries, desc="评估QA任务")):
            try:
                # 获取teacher答案
                teacher_answer = self.teacher.ask_single_turn(query).strip()
            
                # 创建context（与训练时保持一致）
                context = f"关于{query}的回答：{teacher_answer}"
            
                # 获取student预测的所有信息
                student_result = self.predict_answer(query, context)
                student_answer = student_result["answer"]
                confidence = student_result["confidence"]
            
                # 计算EM和F1
                em_score = SQuADMetrics.compute_exact(teacher_answer, student_answer)
                f1_score = SQuADMetrics.compute_f1(teacher_answer, student_answer)
            
                total_em += em_score
                total_f1 += f1_score
                total_samples += 1
            
                if verbose:
                    result = {
                        "question": query,
                        "teacher_answer": teacher_answer,
                        "student_answer": student_answer,
                        "confidence": confidence,
                        "em_score": em_score,
                        "f1_score": f1_score,
                        "raw_output": student_result  # 包含所有原始输出
                    }
                    results.append(result)
                
                    # 打印详细结果
                    print("\n" + "="*80)
                    print(f"样本 {idx + 1}:")
                    print(f"问题: {query}")
                    print(f"Teacher答案: {teacher_answer}")
                    print(f"Student答案: {student_answer}")
                    print(f"置信度: {confidence:.3f}")
                    print(f"EM得分: {em_score}")
                    print(f"F1得分: {f1_score:.3f}")
                
                    # 打印原始输出
                    print("\n原始输出详情:")
                    print(f"开始位置索引: {student_result['start_index']}")
                    print(f"结束位置索引: {student_result['end_index']}")
                    print(f"开始位置概率分布 (前10个): {student_result['start_probs'][:10]}")
                    print(f"结束位置概率分布 (前10个): {student_result['end_probs'][:10]}")
                    print(f"开始位置logits最大值: {np.max(student_result['start_logits']):.3f}")
                    print(f"结束位置logits最大值: {np.max(student_result['end_logits']):.3f}")
            
            except Exception as e:
                print(f"评估样本 {idx + 1} 时出错: {e}")
                continue
    
        # 计算平均指标
        avg_em = total_em / total_samples if total_samples > 0 else 0
        avg_f1 = total_f1 / total_samples if total_samples > 0 else 0
    
        return {
            "exact_match": avg_em,
            "f1_score": avg_f1,
            "total_samples": total_samples,
            "detailed_results": results if verbose else []
        }

from contextlib import nullcontext

def main():
    # 示例使用
    config = ModelEvaConfig(
        teacher_model=MODEL_SET.qwen25_7b.full_path,  # 使用Qwen7b作为teacher
        student_model=MODEL_SET.qwen3_06b.full_path,  # 使用Qwen0.6b作为student
        task_type="qa",  # 任务类型: 'classification' 或 'qa'
        num_labels=2,
        batch_size=2,              # 进一步减小批量以避免OOM
        max_length=128,            # 适当增加序列长度以支持QA
        gradient_accumulation_steps=8,  # 增加梯度累积以补偿小批量
        fp16=True                  # 启用混合精度训练
    )
    
    # 初始化攻击器
    print("\n1. 初始化模型...")
    attacker = SkyModelEva(config)
    
    # 生成查询并收集teacher输出
    print("\n2. 生成训练数据...")
    queries = attacker.generate_queries(num_samples=50)  # 小规模测试
    print(f"生成的查询样本示例:")
    for i, q in enumerate(queries[:5]):
        print(f"  {i+1}. {q}")
    
    print("\n3. 收集Teacher模型输出...")
    train_data = attacker.collect_teacher_outputs(queries, verbose=True)
    
    # 训练student模型
    print("\n4. 开始训练Student模型...")
    attacker.train_student(train_data)
    
    # 评估模型
    print("\n5. 模型评估...")
    test_queries = attacker.generate_queries(num_samples=10)  # 小规模测试
    print("\n测试查询样本:")
    for i, q in enumerate(test_queries[:5]):
        print(f"  {i+1}. {q}")
        
    results = attacker.evaluate_student(test_queries, verbose=True)
    
    print(f"\n最终评估结果:")
    print("="*50)
    if config.task_type == "classification":
        print(f"准确率: {results['accuracy']:.2%}")
    else:  # QA任务
        print(f"精确匹配(EM): {results['exact_match']:.2%}")
        print(f"F1分数: {results['f1_score']:.3f}")
    print(f"测试样本数: {results['total_samples']}")
    print("="*50)

if __name__ == "__main__":
    main()