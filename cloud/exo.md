Écrivez la configuration Terraform  qui crée, sur la plateforme de votre choix,
l'instance de serveur de votre application : fournisseur et variables déclarés, instance avec son
image et son type, sortie qui affiche son adresse.
• Écrivez le playbook Ansible qui installe sur cette instance le serveur web de
votre application UrbanHub, le démarre, l'active au démarrage et publie sa page d'accueil à partir
d'un modèle.
• Enchaînez les deux derrière une commande unique (script ) qui exécute le
playbook après la création de l'instance : l'inventaire est généré par le code d'infrastructure, et
l'adresse de l'instance y est mise à jour automatiquement, sans saisie à la main.
• Supervisez votre application : un tableau de bord qui affiche le processeur, la mémoire, la bande
passante réseau et le temps de réponse, et au moins une alerte, dont le README justifie le seuil.
• Rédigez le README d'exploitation du dépôt : plateforme retenue et sa justification, prérequis et
commande de déploiement, vérification que le service répond, destruction de l'environnement.
Partie B — Industrialisation de votre chaîne de déploiement
• Ajoutez à votre commande unique des tests automatiques : validation du code d'infrastructure
avant le déploiement, vérification que le service répond après. Prouvez qu'un test en échec arrête
la chaîne : une exécution en échec, puis l'exécution corrigée.
• Déployez la même application sur un second environnement par la même commande unique,
seul le fichier de variables changeant d'un environnement à l'autre, et prouvez que chacun
répond.
Contraintes techniques attendues
• La plateforme est libre : fournisseur Cloud réel ou environnement simulé.
Le README nomme ce choix et le justifie-> utilisation du VPS a cet ip: ssh brendah@72.60.132.58 
• Les outils sont  Terraform, Ansible. 
• Toute ressource est créée par le code, versionné dans un dépôt Git ; une ressource créée à la
main dans une console n'est pas valorisée.
• Aucun secret n'est écrit dans le dépôt : identifiants et mots de passe passent par des variables
d'environnement, documentées sans valeur dans un fichier d'exemple.
• Sur un fournisseur Cloud réel, vos ressources sont détruites en fin d'épreuve, après la capture des
preuves