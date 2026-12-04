# Demo: Docker + Kubernetes + Argo CD (versão de estudo do artigo)

Uma réplica simplificada do que o grupo fez com o EstudaPlus, só que com uma aplicação fictícia:

| Parte | O que é | Equivale no artigo a |
|---|---|---|
| `frontend/` | Página HTML servida pelo nginx | Frontend Next.js |
| `backend/` | API Python que grava visitas no banco | Backend Django |
| MySQL 8.0 | Banco de dados de verdade | MySQL 8.0 |
| `k8s/` | Arquivos YAML do Kubernetes | Pasta `k8s/` |
| `argocd/` | Application do Argo CD | Pasta `argocd/` |
| `kind-cluster.yaml` | Cluster com 1 control-plane + 2 workers | Igual |

A página mostra **qual Pod respondeu** cada chamada. É assim que você vê o Kubernetes funcionando.

Todos os comandos abaixo são para o **PowerShell**, rodados dentro desta pasta.

---

## 0. Instalar as ferramentas (uma vez só)

```powershell
winget install Docker.DockerDesktop
winget install Kubernetes.kind
winget install Kubernetes.kubectl
```

Feche e abra o PowerShell depois de instalar. Abra o **Docker Desktop** e espere ele ficar verde. Confira:

```powershell
docker --version
kind --version
kubectl version --client
```

---

## 1. Primeiro só com Docker (o que você já conhece)

```powershell
docker compose up --build
```

Abra http://localhost:3000 e clique em **Chamar o backend**. Funciona, mas repare:

- Só existe **um** backend. Ele sempre responde com o mesmo nome.
- Se ele cair, ninguém sobe outro.

Esse é o limite do Docker sozinho. Pare tudo com `Ctrl+C` e depois:

```powershell
docker compose down
```

---

## 2. Criar o cluster Kubernetes

```powershell
kind create cluster --config kind-cluster.yaml
```

Abra o Docker Desktop: vão aparecer **3 contêineres** (`demo-orquestracao-control-plane`, `-worker` e `-worker2`). Cada um é uma "máquina" do cluster. É a Figura 1 do artigo.

```powershell
kubectl get nodes
```

---

## 3. Construir as imagens e entregar ao cluster

```powershell
docker build -t demo-backend:v1 ./backend
docker build -t demo-frontend:v1 ./frontend

kind load docker-image demo-backend:v1 --name demo-orquestracao
kind load docker-image demo-frontend:v1 --name demo-orquestracao
```

O `kind load` copia a imagem para dentro das "máquinas" do cluster. Sem isso, o Kubernetes não acha as imagens, porque elas só existem no seu Docker.

---

## 4. Entregar os YAMLs ao Kubernetes

```powershell
kubectl apply -f k8s/
```

Aqui você **não mandou rodar nada**. Você entregou arquivos dizendo como quer que o cluster fique. Acompanhe os Pods nascendo (o MySQL demora uns 30 a 60 segundos):

```powershell
kubectl get pods -n demo-orquestracao -w
```

Quando todos estiverem `Running`, aperte `Ctrl+C`. Agora veja **em qual máquina** cada Pod caiu:

```powershell
kubectl get pods -n demo-orquestracao -o wide
```

A coluna `NODE` mostra o Worker. Quem escolheu foi o Kubernetes, não você.

---

## 5. Abrir no navegador

```powershell
kubectl port-forward svc/frontend-service -n demo-orquestracao 3000:3000
```

Deixe esse terminal aberto e acesse http://localhost:3000. Clique em **Chamar 10 vezes**.

Na tabela, o nome do Pod do backend vai **alternando** entre os dois. É o `backend-service` dividindo as chamadas entre as réplicas.

> O Pod do frontend fica sempre o mesmo porque o `port-forward` prende a conexão em um Pod só. Isso é normal.

---

## 6. Experimentos (abra outro PowerShell)

### 6.1 Autorrecuperação: matar um Pod

```powershell
kubectl get pods -n demo-orquestracao
kubectl delete pod <NOME-DE-UM-POD-DO-BACKEND> -n demo-orquestracao
kubectl get pods -n demo-orquestracao
```

Um Pod novo, com outro nome, aparece na hora. O Deployment pediu 2 réplicas, então o Kubernetes repõe a que faltou.

### 6.2 Escalar

```powershell
kubectl scale deployment backend --replicas=4 -n demo-orquestracao
kubectl get pods -n demo-orquestracao -o wide
```

Clique de novo em **Chamar 10 vezes**: agora aparecem 4 nomes diferentes. Volte para 2:

```powershell
kubectl scale deployment backend --replicas=2 -n demo-orquestracao
```

### 6.3 Os dados sobrevivem (PersistentVolumeClaim)

Anote o **total de visitas** na página. Depois mate o banco:

```powershell
kubectl delete pod -l app=mysql -n demo-orquestracao
kubectl get pods -n demo-orquestracao -w
```

Quando o MySQL novo ficar `Running`, clique de novo. O total **continua de onde parou**, porque os dados estão no disco (PVC), não no Pod.

### 6.4 Ver os logs de um Pod

```powershell
kubectl logs -l app=backend -n demo-orquestracao --tail=20
```

### 6.5 Ver tudo que existe no namespace

```powershell
kubectl get all -n demo-orquestracao
```

---

## 7. GitOps com o Argo CD

### 7.1 Subir esta pasta para o GitHub

Crie um repositório **público** chamado `demo-orquestracao` no GitHub e rode:

```powershell
git init
git add .
git commit -m "Demo de orquestração"
git branch -M main
git remote add origin https://github.com/SEU-USUARIO/demo-orquestracao.git
git push -u origin main
```

Depois abra `argocd/application.yaml` e troque `SEU-USUARIO` pelo seu usuário do GitHub. Faça commit e push dessa mudança também.

### 7.2 Instalar o Argo CD no cluster

```powershell
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml --server-side --force-conflicts
kubectl get pods -n argocd -w
```

Espere os 7 Pods ficarem `Running` (pode levar uns 2 minutos).

### 7.3 Ligar o Argo CD ao seu repositório

```powershell
kubectl apply -f argocd/application.yaml
```

### 7.4 Abrir a interface

Em outro PowerShell:

```powershell
kubectl port-forward svc/argocd-server -n argocd 8080:443
```

Pegue a senha:

```powershell
$senha = kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}"
[System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($senha))
```

Acesse https://localhost:8080 (aceite o aviso de certificado). Usuário `admin`, e a senha que apareceu. A aplicação deve ficar **Synced** e **Healthy**, como nas Figuras 4 e 5 do artigo.

### 7.5 Mudar o Git e ver o cluster seguir

Abra `k8s/20-backend.yaml`, troque `replicas: 2` por `replicas: 3` e rode:

```powershell
git commit -am "Backend com 3 replicas"
git push
```

Em até 3 minutos o Argo CD aplica sozinho. Para não esperar, clique em **Refresh** na interface. Confira:

```powershell
kubectl get pods -n demo-orquestracao
```

Você não rodou `kubectl apply`. Foi o Argo CD que aplicou.

### 7.6 selfHeal: tentar mexer no cluster na mão

```powershell
kubectl scale deployment backend --replicas=6 -n demo-orquestracao
kubectl get pods -n demo-orquestracao -w
```

Os Pods extras aparecem e logo somem. O Argo CD percebe que o cluster ficou diferente do Git e volta para o que está no Git.

---

## 8. Limpar tudo

```powershell
kind delete cluster --name demo-orquestracao
```

Isso apaga o cluster inteiro, com o Argo CD junto. As imagens Docker continuam no seu computador.

---

## Problemas comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| Pod em `ErrImageNeverPull` ou `ImagePullBackOff` | Imagem não foi carregada no cluster | Repita o passo 3 (`kind load`) |
| Página mostra erro de conexão com o banco | MySQL ainda subindo | Espere o Pod do MySQL ficar `Running` e clique de novo |
| Frontend em `CrashLoopBackOff` logo no início | Subiu antes do `backend-service` existir | Ele reinicia sozinho; espere uns segundos |
| `kind create cluster` falha | Docker Desktop fechado | Abra o Docker Desktop e tente de novo |
| Argo CD não acha o repositório | Repositório privado ou `SEU-USUARIO` não trocado | Deixe o repositório público e confira o `application.yaml` |
