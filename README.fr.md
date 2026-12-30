# gridcaliper

**Mesurer un petit objet à partir d'une seule photo prise sur du papier quadrillé.**

[English version](README.md)

![Un stylo photographié sur du papier quadrillé, puis son diamètre tout le long du corps](docs/images/from-photo-to-profile.png)

Pose l'objet sur une feuille à carreaux, prends une photo d'en haut, et lis les cotes en millimètres. Le quadrillage donne l'échelle, la perspective et la déformation de l'objectif. Il n'y a ni mire à imprimer, ni pièce de monnaie à poser.

Les objets ronds (stylos, manches, tiges, boutons) sont traités à part. Leurs bords sont au-dessus du papier, donc une photo les montre toujours trop gros. gridcaliper déduit la hauteur de la forme elle-même et retire cette erreur. Tu obtiens le diamètre **tout le long de l'objet**, prêt à être retiré d'un modèle 3D.

## Est-ce pour toi ?

| Ta situation | Commande |
|---|---|
| On t'envoie la photo d'une pièce que tu n'as pas en main | `view`, puis `caliper` |
| Tu dessines un support ou une bague pour un objet conique, et un seul diamètre ne suffit pas | `round --export scad` ou `freecad` |
| Tu veux des cotes depuis un script ou un assistant, avec une erreur annoncée | toutes, ou l'API Python |
| Tu as un pied à coulisse et il te faut un diamètre | Prends le pied à coulisse : plus rapide et plus précis |
| Il te faut une tolérance sous 0,1 mm | Pas cet outil |
| L'objet n'est ni rond ni à six pans | `caliper`, avec une hauteur connue. `round` donnerait un résultat faux |
| Tu veux le contour d'un outil plat pour un rangement | [Tracefinity](https://github.com/tracefinity/tracefinity) ou [GridSnap](https://github.com/danimap27/gridsnap) |

## Installer

Il faut Python 3.10 ou plus récent.

```bash
pip install git+https://github.com/Arnvalen/gridcaliper
```

## Utiliser

```bash
gridcaliper view photo.jpg                                          # photo redressée et graduée en mm
gridcaliper caliper photo.jpg 5.0,-8.6 14.2,1.2 --height 2          # distance entre deux bords
gridcaliper round stylo.jpg --at 38 106 --export scad freecad stl csv # diamètre tout le long d'un objet rond
```

- Pour `caliper`, lis deux points approximatifs sur la vue. L'outil trouve le bord net à côté de chacun. `--height` est la hauteur de ces bords au-dessus du papier.
- Pour `round`, la hauteur est calculée. Ouvre toujours l'image écrite à côté des résultats : le trait bleu doit suivre l'objet.
- Options utiles : `--pitch 5` (carreaux de 5 mm, 4 par défaut), `--section hex` (six pans), `--axis x1,y1:x2,y2` (objet blanc, transparent ou métallique), `--flip` (mesurer depuis le gros bout).
- Deux photos du même objet, tourné d'un quart de tour sur lui-même, révèlent un corps ovale ou triangulaire.

Dans OpenSCAD :

```openscad
use <stylo.scad>
difference() {
  mon_support();
  part(clearance = 0.2);   // le stylo, plus gros de 0,2 mm
}
```

Dans FreeCAD : ouvre `stylo.FCStd`, un document modifiable. Son tableau contient tous les diamètres et le jeu, et le corps suit. Retire-le de ta pièce avec *Pièce > Booléen > Soustraction*. Si FreeCAD n'est pas trouvé sur ton ordinateur, exécute une fois `stylo.FCMacro` dans FreeCAD pour obtenir ce document.

## Avec un agent IA

Le dépôt contient une skill qui apprend à un agent à choisir la bonne commande, à contrôler l'image et à annoncer l'erreur. Il suffit ensuite d'envoyer une photo et de demander, par exemple, « fais une bague pour ce manche ».

Dans Claude Code :

```
/plugin marketplace add Arnvalen/gridcaliper
/plugin install gridcaliper@gridcaliper
```

Pour un autre agent, donne-lui [skills/gridcaliper/SKILL.md](skills/gridcaliper/SKILL.md). C'est un simple texte, utilisable sans l'extension.

## Réussir la photo

- Tiens le téléphone au-dessus de l'objet, à 25 cm environ, sans zoom.
- Garde la feuille à plat, avec quelques carreaux libres tout autour.
- Tourne l'objet de 30 à 45° par rapport aux lignes.
- Choisis une lumière douce. Une ombre dure collée à l'objet cache son bord.
- Garde le fichier d'origine, en JPEG. Les messageries réduisent la photo et retirent la focale : une telle copie de l'exemple donne environ 0,1 mm de moins.
- Contrôle ton papier une fois avec une règle : 25 carreaux de 4 mm font 100 mm.

## Quelle précision ?

Compte environ **± 0,15 mm** sur un diamètre. C'est une estimation prudente, pas une valeur certifiée :

- Sur des photos de synthèse d'objets colorés ou noirs aux cotes connues, l'erreur reste sous 0,1 mm. Les tests automatiques le vérifient.
- Deux photos du même stylo, prises à 58 et 166 mm, donnent 8,19 et 8,28 mm. Sans la correction de hauteur, elles donnaient 8,72 et 8,47 mm.
- Aucun objet réel n'a encore été comparé à un pied à coulisse. **[Tu peux aider](CONTRIBUTING.md).**

Points faibles connus : `round` ne voit pas qu'un objet est plat (une plaque de 40 mm de large et 3 d'épaisseur serait lue environ 2,6 mm trop étroite), un objet blanc collé à son ombre peut être lu jusqu'à 0,4 mm trop fin, et un filetage est lu près de son fond. Détails (en anglais) : [docs/accuracy.md](docs/accuracy.md) et [docs/how-it-works.md](docs/how-it-works.md).

## D'où ça vient

Tout a commencé avec un traceur à stylos fait à partir d'une petite imprimante 3D. Chaque stylo demandait deux bagues, et les stylos n'ont ni la même taille ni un corps régulier. Les photos sur papier quadrillé étaient déjà sur le bureau : le quadrillage est devenu la règle. Le stylo n'est que le premier usage.

La comparaison avec les autres outils est dans la [version anglaise](README.md#other-tools).

## Licence

[Apache 2.0](LICENSE). Tu peux l'utiliser, le modifier et le vendre, à une condition : **citer le travail d'origine**. Si tu partages le code ou une version modifiée, garde le contenu de [NOTICE](NOTICE), avec le nom et le lien, et dis ce que tu as changé.

Si tu publies seulement quelque chose fait avec l'outil, comme une pièce, un article ou une vidéo, rien n'est obligatoire, mais un lien vers cette page fait plaisir.
