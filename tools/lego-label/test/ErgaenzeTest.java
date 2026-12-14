import de.max.legolabel.Hochlader;

import java.io.File;

/**
 * Ergänzt einen Datenordner in der Freigabe mit zwei Fotos eines Steins:
 *   java ErgaenzeTest <lokal> <basis-url> <token> <wurzel> <sicherung> <stempel> <teil> <foto1> <foto2>
 * Die Fotos (relativ zu <lokal>) landen als LL_test_1.jpg / LL_test_2.jpg im Ordner des Teils.
 */
public class ErgaenzeTest {
    public static void main(String[] a) throws Exception {
        String teil = a[6];
        String[][] dateien = {{a[7], "sorted/" + teil + "/LL_test_1.jpg"}, {a[8], "sorted/" + teil + "/LL_test_2.jpg"}};
        Hochlader.Tabelle labels = new Hochlader.Tabelle("sorted/labels.csv", "file,part,color,brick_id,view", true, false, new String[][]{
                {teil + "/LL_test_1.jpg", teil + "/LL_test_1.jpg," + teil + ",black,LL_test_1,oben"},
                {teil + "/LL_test_2.jpg", teil + "/LL_test_2.jpg," + teil + ",black,LL_test_1,seite"}});
        Hochlader.Tabelle boxen = new Hochlader.Tabelle("sorted/boxes.csv", "file,x_min,y_min,x_max,y_max,status", false, false, new String[][]{
                {teil + "/LL_test_1.jpg", teil + "/LL_test_1.jpg,0.10000,0.20000,0.30000,0.40000,ok"},
                {teil + "/LL_test_2.jpg", teil + "/LL_test_2.jpg,0.11000,0.21000,0.31000,0.41000,ok"}});
        Hochlader.Tabelle gruppen = new Hochlader.Tabelle("gruppen/boxes.csv", "file,x_min,y_min,x_max,y_max,part,color", false, false, new String[][]{
                {"LL_test_g.jpg", "LL_test_g.jpg,0.1,0.1,0.2,0.2,3005,yellow"}, {"LL_test_g.jpg", "LL_test_g.jpg,0.3,0.3,0.4,0.4,_unklar,"}});
        System.out.println(Hochlader.ergaenze(a[1], a[2], a[3], a[4], a[5], new File(a[0]), dateien,
                new Hochlader.Tabelle[]{labels, boxen, gruppen}, null));
    }
}
