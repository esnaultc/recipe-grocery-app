# recipe-grocery-app

Playing around with AI (Gemini 4 Hydrogen, straight from google.com AI mode)
to build an android app for recipes and grocery list.

The idea was "can I make a working android app with only an android tablet that
can run a basic linux, free tools, and some coding knowledge?". Because of the
tablet's - and my own - limitations, Gemini suggested to develop the app in
python with [flet](https://flet.dev/docs/), and use Github actions to build and
package the app. A Zip file is then available under the Actions tab, that can
be downloaded on an android phone, unzipped and installed.

Few design choices:

- the recipes, ingredients and grocery list are stored in local SQL databases
- the grocery list can be exported to the clipboard
- the recipes can be exported to the clipboard, with a JSON format. Users can
  paste the recipes to a file and restore later by copy-paste the text into the app
- inversely, new recipes can be imported in bulk in JSON formatted text
- there is no data left on the device upon uninstalling the app, and it cannot
  write to disk directly: I did not want to touch on device permissions and paths
  to save files
- the simplest option for backup seemed to be a copy-paste by user, with the downsides that
  it relies on remembering to manually backup, and that large recipe databases might
  reach the buffer size limit

This app has been minimally tested on my phone (Pixel 6a), but not tested on any other
device.
