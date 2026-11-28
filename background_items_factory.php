<?php

/** @var \Illuminate\Database\Eloquent\Factory $factory */
$factory->define(Background_items_model::class, function (Faker\Generator $faker) {
    $items = [
        ['Google Chrome', 'Google LLC', 'EQHXZ8M8AV', 'com.google.Chrome', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'],
        ['Microsoft Excel', 'Microsoft Corporation', 'UBF8T346G9', 'com.microsoft.Excel', '/Applications/Microsoft Excel.app/Contents/MacOS/Microsoft Excel'],
        ['Microsoft Word', 'Microsoft Corporation', 'UBF8T346G9', 'com.microsoft.Word', '/Applications/Microsoft Word.app/Contents/MacOS/Microsoft Word'],
        ['Slack', 'Slack Technologies', 'BQR82RBBHL', 'com.tinyspeck.slackmacgap', '/Applications/Slack.app/Contents/MacOS/Slack'],
        ['zoom.us', 'Zoom Video Communications', 'BJ4HAAB9B3', 'us.zoom.xos', '/Applications/zoom.us.app/Contents/MacOS/zoom.us'],
        ['Safari', 'Apple Inc.', 'Apple', 'com.apple.Safari', '/Applications/Safari.app/Contents/MacOS/Safari'],
    ];
    list($name, $developer, $team, $bundle, $exe) = $faker->randomElement($items);

    return [
        'user' => $faker->randomElement(['demo', 'office', 'labadmin']),
        'btm_index' => $faker->numberBetween(0, 40),
        'name' => $name,
        'developer_name' => $developer,
        'url' => 'file://' . $exe,
        'team_id' => $team,
        'assoc_bundle_id' => $bundle,
        'type' => $faker->randomElement(['app', 'agent', 'daemon', 'login item']),
        'identifier' => $bundle,
        'generation' => $faker->numberBetween(1, 5),
        'parent_id' => '',
        'executable_path' => $exe,
        'state_enabled' => $faker->randomElement(['True', 'True', 'False']),
        'state_allowed' => $faker->randomElement(['True', 'True', 'False']),
        'state_visible' => 'True',
        'state_notified' => $faker->randomElement(['True', 'False']),
        'embedded_item_ids' => json_encode([]),
    ];
});
