import numpy as np
from scipy.linalg import cholesky, polar, schur

np.set_printoptions(precision=3, suppress=True)

# ------------------------
# 1. Eigen-decomposition
# ------------------------
A_eig = np.array([[2, 1], [1, 3]])
eigvals, eigvecs = np.linalg.eig(A_eig)
print("Eigen-decomposition:")
print("Matrix:\n", A_eig)
print("Eigenvalues:", eigvals)
print("Eigenvectors:\n", eigvecs)
print("-" * 50)

# ------------------------
# 2. SVD
# ------------------------
A_svd = np.array([[1, 2, 3], [4, 5, 6]])
U, S, Vt = np.linalg.svd(A_svd)
print("Singular Value Decomposition (SVD):")
print("Matrix:\n", A_svd)
print("U:\n", U)
print("Singular values:", S)
print("Vt:\n", Vt)
print("-" * 50)

# ------------------------
# 3. LU decomposition
# ------------------------
from scipy.linalg import lu

A_lu = np.array([[3, 1, 2], [6, 3, 4], [3, 1, 5]])
P, L, U = lu(A_lu)
print("LU decomposition:")
print("Matrix:\n", A_lu)
print("Permutation P:\n", P)
print("L:\n", L)
print("U:\n", U)
print("-" * 50)

# ------------------------
# 4. Cholesky decomposition
# ------------------------
A_chol = np.array([[4, 2], [2, 3]])
L_chol = cholesky(A_chol, lower=True)
print("Cholesky decomposition:")
print("Matrix:\n", A_chol)
print("L (lower triangular):\n", L_chol)
print("-" * 50)

# ------------------------
# 5. QR decomposition
# ------------------------
A_qr = np.array([[1, 2], [3, 4], [5, 6]])
Q, R = np.linalg.qr(A_qr)
print("QR decomposition:")
print("Matrix:\n", A_qr)
print("Q:\n", Q)
print("R:\n", R)
print("-" * 50)

# ------------------------
# 6. Polar decomposition
# ------------------------
A_polar = np.array([[1, 2], [3, 4]])
U_polar, P_polar = polar(A_polar)
print("Polar decomposition:")
print("Matrix:\n", A_polar)
print("Unitary/orthogonal U:\n", U_polar)
print("Positive semidefinite P:\n", P_polar)
print("-" * 50)

# ------------------------
# 7. Schur decomposition
# ------------------------
A_schur = np.array([[1, 2], [3, 4]])
T, Q_schur = schur(A_schur)
print("Schur decomposition:")
print("Matrix:\n", A_schur)
print("Q (orthogonal/unitary):\n", Q_schur)
print("T (upper triangular):\n", T)
print("-" * 50)
