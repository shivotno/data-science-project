import de.max.legolabel.Hochlader;

import java.io.File;
import java.nio.file.Files;

/** Packt ein ZIP aus einem Ordner und lädt es hoch: java HochladerTest <wurzel> <basis-url> <token> <ordner> <zipname> <datei>… */
public class HochladerTest {
    public static void main(String[] a) throws Exception {
        File wurzel = new File(a[0]);
        String[][] dateien = new String[a.length - 5][];
        for (int i = 5; i < a.length; i++) dateien[i - 5] = new String[]{a[i], "sorted/test/" + new File(a[i]).getName()};
        String[][] texte = {{"sorted/labels.csv", "file,part,color,brick_id,view\n"}, {"LIESMICH.txt", "Test\n"}};
        File zip = Files.createTempFile("ll", ".zip").toFile();
        Hochlader.zip(wurzel, zip, dateien, texte, null);
        System.out.println("ZIP " + zip.length() + " Bytes");
        long[] letzte = {0};
        Hochlader.lade(a[1], a[2], a[3], zip, a[4], (e, g) -> letzte[0] = e);
        System.out.println("hochgeladen, gemeldet " + letzte[0] + " Bytes");
        zip.delete();
    }
}
