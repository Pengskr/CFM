# CFM 路径规划引导区域生成器项目综述

本项目基于去噪扩散概率模型（DDPM/IDDPM）与条件流匹配（Conditional Flow Matching, CFM）技术，旨在生成连接地图起点和终点的**最优联通区域**（Optimal Connected Region）。该区域后续将直接用于指导经典采样算法——**Informed RRT\*** 的启发式采样，从而加速高维空间下的最优路径搜索。

---

## 1. 项目核心任务与数据格式

*   **输入数据**：
    *   `M_o`（Obstacle Map，障碍物地图）：单通道灰度图，其中障碍物区域（墙壁）值被映射为 `-1.0`（不可通行），自由区域（空间）为 `1.0`。
    *   `M_r`（Radar/Color Map，红蓝标记图）：3通道 RGB 图，是在地图基础上加入了起点（红色）和终点（蓝色）信息的多维度地图特征。
*   **生成目标**：
    *   `P`（Path，最优联通区域）：单通道灰度图，代表**最优联通区域**（通过将 A\* 算法搜索出的最短路径进行一定像素的扩充/膨胀，如 20 像素得到的带状通路区域）。模型采样输出该联通区域，用于指导 Informed RRT\* 的采样范围。

---

## 2. 核心技术与方法

项目集成了两种主流的生成式模型框架，均支持两种特征融入机制，并通过多种物理约束和加权损失来优化联通区域的连通性与避障性能。

### 2.1 生成式建模框架 (Generative Paradigms)
1.  **改进的去噪扩散概率模型 (IDDPM)**：
    *   继承并优化了 OpenAI 的 `improved-diffusion` 基础架构。
    *   采用前向逐步加噪过程 $q(x_t|x_0)$，并在反向去噪过程 $p(x_{t-1}|x_t)$ 中逐步将随机噪声还原为联通区域。
    *   推理阶段支持通过步长跳过（Spaced Diffusion，如 DDIM 20步）进行加速采样。
2.  **条件流匹配 (Conditional Flow Matching, CFM)**：
    *   定义在 [cfm.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/cfm.py) 中，继承自 `GaussianDiffusion` 以实现无缝替换。
    *   基于最优传输（Optimal Transport, OT）构建从简单噪声分布 $x_0$ 到目标联通区域分布 $x_1$ 的概率路径和目标流速场。
    *   推理采样时使用常微分方程求解器（ODE Solver，如 Euler 欧拉法）在 $t \in [0, 1]$ 之间进行单向积分（通常 10~20 步即可），采样速度大幅领先于传统扩散模型。

### 2.2 特征输入与注入机制 (Conditioning Mechanisms)
无论使用 IDDPM 还是 CFM 框架，系统均提供以下两种将地图条件（`M_r`）输入给 U-Net 的融合机制：
1.  **通道拼接范式 (Concat)**：
    *   将噪声特征图 $x$ 与地图图 $M_r$ 在通道维度直接拼接（通常为 1 通道输入噪声 + 3 通道地图 = 4 通道输入），送入 U-Net 的首层输入。
2.  **特征注入范式 (MFF + MCA)**：
    *   **RRDB 地图编码器**（[RRDB.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/RRDB.py)）：一个独立的高精特征提取器，对 $M_r$ 进行分层下采样和密集残差提取，确保多尺度地图特征在空间和通道维度上与 U-Net 对齐。激活函数采用 SiLU，并去除了传统的缩放系数以增强对边界（如窄通道）的敏感度。
    *   **多尺度特征融合模块 (MFF)**（[MFF.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/MFF.py)）：在 U-Net 编码器的每次下采样前，将 U-Net 的噪声特征图 $x_f$ 与地图特征图 $m_f$ 进行拼接，并利用卷积进行动态特征融合。
    *   **地图条件注意力模块 (MCA)**（[MCA.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/MCA.py)）：在 U-Net 瓶颈（Bottleneck）处，通过并行的空间注意力和通道注意力两条分支，对 U-Net 低分辨率高维特征与地图编码器输出进行加权融合。

### 2.3 路径规划的约束与优化 (Path Constraints)
*   **空间掩码流 (Spatially Masked Flow)**：在扩散前向加噪或 CFM 初值设定中，将障碍物区域（`M_o == -1`）强行固定为 `-1.0`（不可通行）。在 CFM 训练时，将障碍物区域的真实流速强制设为 `0`，使得网络学习到“障碍物区域内部粒子不流动”的物理先验。
*   **空间加权损失与权重退火 (Weighted Loss & Annealing)**：对障碍物内的预测误差施加惩罚权重 `weight_obs`（自由区域为 1.0）。在训练的前 80% 阶段，`weight_obs` 从 1.0 线性增长到 50.0（权重退火），以引导模型在后期优先学习如何避开障碍物，降低碰撞率。
*   **二值化后处理过滤**：通过 `sample_filter` 对模型生成的浮点联通区域图进行阈值（`threshold_255=150`）过滤，滤除由于卷积感受野跨越边界产生的边缘模糊，最终还原为 $[-1, 1]$ 范围的洁净连通通道。

---

## 3. 本项目的不同之处与创新点

本项目的核心创新在于**生成式算法在经典机器人路径规划中的应用模式**以及**面向物理约束的改进设计**，而非特征输入方式本身（输入方式仅为配套的融合方案）：

1.  **创新生成目标：引导区域生成（Guided Regions）而非单一轨迹**：
    *   *传统方法*：通常让生成模型直接输出一维的线状路径。这在复杂地图下极易因单个像素断裂导致路径失效。
    *   *本项目*：模型学习并输出连接起终点的**拓扑联通带状区域**（由 A\* 最短路径拓扑扩充得到）。该区域容错率高，能够排除地图中大量无关的可行域，后续作为 **Informed RRT\*** 采样的启发式边界，将经典几何规划与生成式深度学习完美结合。
2.  **生成框架替换：条件流匹配 (CFM) 代替 IDDPM**：
    *   引入流匹配（CFM）框架，将图像生成中表现优异的 Optimal Transport 概率路径应用于联通区域的流向生成。相比扩散模型，CFM 具有直线的向量场轨迹，收敛更快，通过常微分方程（ODE）求解器在少至 10~20 步内即可输出无断连的联通区。
3.  **障碍物硬约束与速度场物理阻断**：
    *   在 CFM 的前向流定义中加入了硬性的空间掩码。流匹配网络的目标流速在障碍物内被定义为 0，这与经典流体力学或物理阻隔相契合，使得模型能够生成完全不穿模、紧贴墙壁边缘的高质量联通区。
4.  **动态退火惩罚设计**：
    *   在损失函数中针对障碍物区域引入动态退火权重（Weight Annealing）。该方法使模型在初期重点学习起点到终点的宏观联通性，中后期则强制压低碰撞率（Collision Rate），保证了联通区域对于 RRT\* 采样的安全指导意义。

---

## 4. 关键代码文件说明

| 文件名 | 功能与职责 |
| :--- | :--- |
| [unet.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/unet.py) | **核心模型**。定义了融合 MFF/MCA 的 `UNetModel_with_MFF_MCA` 和常规的 `UNetModel_without_MFF_MCA`。 |
| [cfm.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/cfm.py) | **流匹配类**。实现 CFM 流采样、速度场预测、Spatially Masked Flow、障碍物退火加权 Loss 以及 ODE 推理积分。 |
| [RRDB.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/RRDB.py) | **地图特征提取器**。基于密集残差块的地图编码器，为多尺度特征融合提供匹配分辨率的地图特征图。 |
| [MFF.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/MFF.py) | **多尺度特征融合**。在 U-Net 编码器中动态压缩并融合当前层的噪声特征和地图编码特征。 |
| [MCA.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/MCA.py) | **注意力融合**。在 U-Net 瓶颈处利用空间和通道注意力融合深层特征。 |
| [gaussian_diffusion.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/gaussian_diffusion.py) | **基础扩散算法**。定义经典 DDPM 的加噪、去噪和 DDIM 跳步采样过程。 |
| [dataset.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/dataset.py) | **数据加载**。读取三元组 $(M_o, M_r, P)$，将扩充后的 A\* 最短路径区域 $P$ 和地图转换至 $[-1, 1]$ 范围。 |
| [train_util.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/train_util.py) | **训练循环**。控制训练进度，支持梯度累加、EMA、在线采样评估和生成指标折线图。 |
| [losses.py](file:///c:/Users/pengs/Desktop/IDDPM/improved_diffusion/losses.py) | **评估指标**。用于计算生成联通区域与真实膨胀区域 of 重合度 F1-score。 |

---

## 5. 训练与评估流程

1.  **Dataloader**：从数据集中读取 obstacle map ($M_o$)、起终点地图 ($M_r$) 及 A\* 路径扩充区域 ($P$)。
2.  **损失监控**：
    *   `mse` / `loss`：整体预测误差。
    *   `mse_obs`：记录障碍物区域内的流动误差（应趋近于0）。
    *   `mse_free`：记录自由区域内的流动误差。
3.  **在线采样与指标计算**：
    在每个 `log_interval` 步数，模型会调用 `inference_sample` 生成联通区域，并计算：
    *   **F1-Score**：二值化后，评估生成的联通带与真实扩充带的像素匹配程度。
    *   **Collision Rate（碰撞率）**：
        $$\text{Collision Rate} = \frac{\text{生成的联通区像素} \cap \text{地图障碍物像素}}{\text{生成的联通区总像素}}$$
        衡量生成的联通区域侵入障碍物内部的比例。
    *   保存 `metrics_curve_{step}.png` 和可视化对比图 `batch_sample_{step}.png`，为超参数调整（如过滤阈值 `threshold_255`）提供直观依据。
